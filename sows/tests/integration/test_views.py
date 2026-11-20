import json
import re
from uuid import uuid4

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse
from django.contrib.auth.models import User
from django.test import override_settings
from django.utils import timezone
from datetime import date, timedelta

from farms.models import AuditLogModel
from sows.domain.vaccinations import vaccination_cycle_id
from sows.models import (
    MortalityReportModel,
    SowEventModel,
    SowModel,
    VaccinationCycleModel,
    VaccinationPlanModel,
)
from farms.services.farm_service import get_or_create_user_farm
from sows.services.sow_repository import SowRepository


def response_messages(response):
    return [str(message) for message in get_messages(response.wsgi_request)]


def vaccination_selection(plan, sow, scheduled_date):
    cycle_id = vaccination_cycle_id(plan.id, scheduled_date)
    return f"{plan.id}|{sow.id}|{cycle_id}|{scheduled_date.isoformat()}"


@pytest.mark.django_db
class TestSowViews:
    @pytest.fixture
    def setup_client(self, client):
        user = User.objects.create_user(username='testuser', password='password')
        client.user = user
        client.farm = get_or_create_user_farm(user)
        client.login(username='testuser', password='password')
        return client

    @override_settings(DEBUG=False, TESTING=False, ALLOWED_HOSTS=['testserver'])
    def test_login_view_redirects_to_https_in_production(self, client):
        response = client.get(reverse('login'))

        assert response.status_code == 302
        assert response['Location'].startswith('https://testserver/login/')

    def test_dashboard_view_access(self, setup_client):
        url = reverse('dashboard')
        response = setup_client.get(url)
        assert response.status_code == 200

    def test_modules_home_view_access(self, setup_client):
        response = setup_client.get(reverse('modules_home'))
        assert response.status_code == 200

    def test_add_sow_view_get(self, setup_client):
        url = reverse('add_sow')
        response = setup_client.get(url)
        assert response.status_code == 200

    def test_add_sow_view_post(self, setup_client):
        url = reverse('add_sow')
        response = setup_client.post(url, {
            'ear_tag': 'NEW-SOW-99',
            'entry_date': '2023-10-10'
        })
        assert response.status_code == 302 # Przekierowanie po sukcesie
        assert SowModel.objects.filter(ear_tag='NEW-SOW-99', farm=setup_client.farm).exists()
        assert "Maciora została dodana." in response_messages(response)

    def test_sow_detail_view(self, setup_client):
        sow = SowModel.objects.create(ear_tag="DETAIL-1", farm=setup_client.farm)
        url = reverse('sow_detail', args=[sow.id])
        response = setup_client.get(url)
        assert response.status_code == 200
        content = response.content.decode()
        assert 'Dodaj zdarzenie tej maciory' in content
        assert 'Edytuj dane maciory' in content
        assert 'ID systemu' not in content
        assert 'Bieżący cykl' in content
        assert 'Ostatnie zdarzenia' not in content

    def test_sow_detail_shows_nearest_operational_task_and_active_plan(self, setup_client):
        sow = SowModel.objects.create(ear_tag="DETAIL-TASK", farm=setup_client.farm)
        SowEventModel.objects.create(
            sow=sow,
            event_type='INSEMINATION',
            event_date=date.today() - timedelta(days=35),
            details={'technician': 'Jan'},
        )
        VaccinationPlanModel.objects.create(
            farm=setup_client.farm,
            name='Plan całego stada',
            days_after_event=120,
            event_source='INSEMINATION',
            scope=VaccinationPlanModel.SCOPE_ALL,
        )

        response = setup_client.get(reverse('sow_detail', args=[sow.id]))
        content = response.content.decode()

        assert response.status_code == 200
        assert 'Najbliższa czynność' in content
        assert 'USG zaległe o 5 dni' in content
        assert 'Aktywne plany szczepień' in content
        assert 'Plan całego stada' in content

    def test_sow_detail_does_not_show_pre_start_vaccination_as_next_task(
        self,
        setup_client,
    ):
        today = timezone.localdate()
        sow = SowModel.objects.create(
            ear_tag="DETAIL-OLD-VACCINATION",
            farm=setup_client.farm,
            entry_date=today - timedelta(days=120),
        )
        SowEventModel.objects.create(
            sow=sow,
            event_type="FARROWING",
            event_date=today - timedelta(days=60),
        )
        VaccinationPlanModel.objects.create(
            farm=setup_client.farm,
            name="Nowy plan bez historii",
            days_after_event=5,
            event_source="FARROWING",
            starts_on=today,
            scope=VaccinationPlanModel.SCOPE_ALL,
        )

        response = setup_client.get(reverse('sow_detail', args=[sow.id]))
        content = response.content.decode()

        assert response.status_code == 200
        assert "Szczepienie: Nowy plan bez historii" not in content
        assert "Brak zaplanowanej czynności wymagającej uwagi." in content
        assert "Nowy plan bez historii" in content

    def test_archived_sow_detail_hides_new_event_action_and_keeps_history_correction(self, setup_client):
        sow = SowModel.objects.create(
            ear_tag="DETAIL-ARCHIVED",
            farm=setup_client.farm,
            is_archived=True,
            archive_reason=SowModel.ARCHIVE_REASON_DEATH,
            death_date=date.today(),
        )
        event = SowEventModel.objects.create(
            sow=sow,
            event_type='INSEMINATION',
            event_date=date.today() - timedelta(days=20),
            details={'technician': 'Jan'},
        )

        response = setup_client.get(reverse('sow_detail', args=[sow.id]))
        content = response.content.decode()

        assert response.status_code == 200
        assert 'Dodaj zdarzenie' not in content
        assert 'Upadek' in content
        assert reverse('edit_sow', args=[sow.id]) in content
        assert reverse('edit_event', args=[event.id]) in content

    def test_sow_detail_edit_rejects_another_active_sow_number(self, setup_client):
        existing = SowModel.objects.create(ear_tag='DETAIL-EXISTING', farm=setup_client.farm)
        edited = SowModel.objects.create(ear_tag='DETAIL-EDITED', farm=setup_client.farm)

        response = setup_client.post(reverse('sow_detail', args=[edited.id]), {
            'edit_sow': '1',
            'ear_tag': f' {existing.ear_tag.lower()} ',
            'entry_date': edited.entry_date.isoformat(),
        })

        edited.refresh_from_db()
        assert response.status_code == 200
        assert edited.ear_tag == 'DETAIL-EDITED'
        assert 'Aktywna maciora o tym numerze' in response.context['form'].errors['ear_tag'][0]

    def test_add_vaccination_plan_view_get_and_post(self, setup_client):
        get_response = setup_client.get(reverse('add_vaccination_plan'))
        content = get_response.content.decode()

        assert get_response.status_code == 200
        assert 'id="vaccination-plan-form"' in content
        assert 'id="id_trigger_type"' in content
        assert 'id="vaccination-before-farrowing-section"' in content
        assert 'id="vaccination-after-event-section"' in content
        assert 'id="vaccination-interval-section"' in content
        assert 'id="vaccination-selected-sows-section"' in content

        post_response = setup_client.post(
            reverse('add_vaccination_plan'),
            {
                'name': 'Parwowiroza',
                'trigger_type': 'BEFORE_FARROWING',
                'days_before_farrowing': '21',
                'reminder_days_ahead': '7',
                'scope': 'ALL',
            },
        )

        assert post_response.status_code == 302

        plan = VaccinationPlanModel.objects.get(
            name='Parwowiroza',
            farm=setup_client.farm,
        )

        assert plan.days_before_farrowing == 21
        assert plan.days_after_event is None
        assert plan.event_source is None
        assert plan.interval_value is None
        assert plan.interval_unit is None
        assert plan.schedule_mode is None
        assert plan.first_due_date is None
        assert plan.scope == VaccinationPlanModel.SCOPE_ALL

    def test_edit_plan_can_reinclude_excluded_sow(self, setup_client):
        sow = SowModel.objects.create(
            farm=setup_client.farm,
            ear_tag='REINCLUDE',
        )
        plan = VaccinationPlanModel.objects.create(
            farm=setup_client.farm,
            name='Różyca',
            interval_value=1,
            interval_unit='YEARS',
            interval_months=None,
            schedule_mode='FIXED',
            first_due_date=date(2026, 7, 1),
            scope='ALL',
            reminder_days_ahead=7,
        )
        plan.excluded_sows.add(sow)

        response = setup_client.post(
            reverse('edit_vaccination_plan', args=[plan.id]),
            {
                'name': plan.name,
                'trigger_type': 'INTERVAL',
                'interval_value': '1',
                'interval_unit': 'YEARS',
                'schedule_mode': 'FIXED',
                'first_due_date': '2026-07-01',
                'scope': 'ALL',
                'reminder_days_ahead': '7',
                'reinclude_sows': [str(sow.id)],
            },
        )

        assert response.status_code == 302

        plan.refresh_from_db()

        assert not plan.excluded_sows.filter(id=sow.id).exists()
        assert plan.interval_value == 1
        assert plan.interval_unit == VaccinationPlanModel.INTERVAL_YEARS
        assert plan.schedule_mode == VaccinationPlanModel.SCHEDULE_FIXED
        assert plan.first_due_date == date(2026, 7, 1)

    def test_delete_plan_is_soft_and_farm_scoped(self, setup_client):
        plan = VaccinationPlanModel.objects.create(
            farm=setup_client.farm,
            name='Soft delete',
            days_before_farrowing=21,
        )
        other_user = User.objects.create_user(username='plan-delete-other')
        other_farm = get_or_create_user_farm(other_user)
        foreign_plan = VaccinationPlanModel.objects.create(
            farm=other_farm,
            name='Foreign plan',
            days_before_farrowing=21,
        )

        foreign_response = setup_client.post(reverse('delete_vaccination_plan', args=[foreign_plan.id]))
        response = setup_client.post(reverse('delete_vaccination_plan', args=[plan.id]))

        assert foreign_response.status_code == 404
        assert response.status_code == 302
        plan.refresh_from_db()
        assert plan.is_active is False

    def test_inactive_plan_can_be_reactivated_with_safe_scope_handling(self, setup_client):
        all_plan = VaccinationPlanModel.objects.create(
            farm=setup_client.farm,
            name='Plan dla wszystkich',
            days_before_farrowing=21,
            scope=VaccinationPlanModel.SCOPE_ALL,
            is_active=False,
        )
        selected_plan = VaccinationPlanModel.objects.create(
            farm=setup_client.farm,
            name='Plan wybranych',
            days_before_farrowing=21,
            scope=VaccinationPlanModel.SCOPE_SELECTED,
            is_active=False,
        )
        other_user = User.objects.create_user(username='plan-reactivate-other')
        foreign_plan = VaccinationPlanModel.objects.create(
            farm=get_or_create_user_farm(other_user),
            name='Obcy plan',
            days_before_farrowing=21,
            is_active=False,
        )

        foreign_response = setup_client.post(
            reverse('reactivate_vaccination_plan', args=[foreign_plan.id])
        )
        all_response = setup_client.post(
            reverse('reactivate_vaccination_plan', args=[all_plan.id])
        )
        selected_response = setup_client.post(
            reverse('reactivate_vaccination_plan', args=[selected_plan.id])
        )

        assert foreign_response.status_code == 404
        assert all_response.status_code == 302
        assert selected_response.status_code == 302
        assert selected_response.url == reverse(
            'edit_vaccination_plan',
            args=[selected_plan.id],
        )
        all_plan.refresh_from_db()
        selected_plan.refresh_from_db()
        assert all_plan.is_active is True
        assert all_plan.requires_configuration is False
        assert selected_plan.is_active is True
        assert selected_plan.requires_configuration is True

    def test_edit_vaccination_plan_changes_trigger_and_clears_old_schedule(
            self,
            setup_client,
    ):
        plan = VaccinationPlanModel.objects.create(
            farm=setup_client.farm,
            name='Różyca cykliczna',
            interval_months=4,
            interval_value=4,
            interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
            schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
            first_due_date=date(2026, 7, 12),
            reminder_days_ahead=7,
            scope=VaccinationPlanModel.SCOPE_ALL,
        )

        response = setup_client.post(
            reverse('edit_vaccination_plan', args=[plan.id]),
            {
                'name': plan.name,
                'trigger_type': 'BEFORE_FARROWING',
                'days_before_farrowing': '21',
                'reminder_days_ahead': '7',
                'scope': 'ALL',
            },
        )

        assert response.status_code == 302

        plan.refresh_from_db()

        assert plan.days_before_farrowing == 21
        assert plan.days_after_event is None
        assert plan.event_source is None
        assert plan.interval_value is None
        assert plan.interval_unit is None
        assert plan.interval_months is None
        assert plan.schedule_mode is None
        assert plan.first_due_date is None

    def test_add_edit_and_delete_event_views(self, setup_client):
        sow = SowModel.objects.create(ear_tag="FLOW-1", farm=setup_client.farm)

        add_get = setup_client.get(reverse('add_event', args=[sow.id]))
        assert add_get.status_code == 200

        add_post = setup_client.post(reverse('add_event', args=[sow.id]), {
            'event_type': 'INSEMINATION',
            'event_date': '2026-06-01',
            'technician': 'Jan',
        })
        assert add_post.status_code == 302
        assert "Zdarzenie zostało dodane." in response_messages(add_post)
        event = SowEventModel.objects.get(sow=sow)
        assert event.details == {'technician': 'Jan'}

        edit_get = setup_client.get(reverse('edit_event', args=[event.id]))
        assert edit_get.status_code == 200

        edit_post = setup_client.post(reverse('edit_event', args=[event.id]), {
            'event_type': 'PREGNANCY_CHECK',
            'event_date': '2026-06-30',
            'pregnancy_result': 'TAK',
        })
        assert edit_post.status_code == 302
        assert "Zdarzenie zostało zaktualizowane." in response_messages(edit_post)
        event.refresh_from_db()
        assert event.event_type == 'PREGNANCY_CHECK'
        assert event.details == {'result': 'TAK'}

        delete_post = setup_client.post(reverse('delete_event', args=[event.id]))
        assert delete_post.status_code == 302
        assert "Zdarzenie zostało usunięte." in response_messages(delete_post)
        assert not SowEventModel.objects.filter(id=event.id).exists()

    def test_bulk_pregnancy_check_view_creates_events(self, setup_client):
        sow = SowModel.objects.create(ear_tag="USG-1", farm=setup_client.farm)
        SowEventModel.objects.create(
            sow=sow,
            event_type='INSEMINATION',
            event_date=date.today() - timedelta(days=31),
            details={},
        )

        get_response = setup_client.get(reverse('bulk_pregnancy_check'))
        assert get_response.status_code == 200

        post_response = setup_client.post(reverse('bulk_pregnancy_check'), {
            f'result_{sow.id}': 'NIE',
        })

        assert post_response.status_code == 302
        assert "Zapisano wyniki badań macior: 1." in response_messages(post_response)
        assert SowEventModel.objects.filter(
            sow=sow,
            event_type='PREGNANCY_CHECK',
            details={'result': 'NIE'},
        ).exists()

    def test_bulk_vaccinate_confirmation_and_save(self, setup_client):
        sow = SowModel.objects.create(
            ear_tag="VAC-1",
            farm=setup_client.farm,
            entry_date=date.today() - timedelta(days=30),
        )
        plan = VaccinationPlanModel.objects.create(
            name='Parwo',
            interval_months=1,
            interval_value=1,
            interval_unit='MONTHS',
            schedule_mode='FROM_LAST_COMPLETED',
            first_due_date=date.today(),
            reminder_days_ahead=7,
            farm=setup_client.farm,
        )

        dashboard = setup_client.get(reverse('dashboard'))
        dashboard_content = dashboard.content.decode()
        assert dashboard.status_code == 200
        assert "Do obsługi" in dashboard_content
        assert "Szczepienie maciory VAC-1" in dashboard_content

        confirm_page = setup_client.get(reverse('bulk_vaccinate'))
        assert confirm_page.status_code == 200
        content = confirm_page.content.decode()
        assert "Panel szczepień" in content
        assert "Maciora VAC-1" in content
        assert content.count("Zarejestruj zaznaczone szczepienia") == 1
        assert "Zarejestruj szczepienie" not in content
        assert "Pomiń to szczepienie" in content
        assert "Usuń szczepienie dla tej maciory" in content
        toggle = re.search(r'<button\b[^>]*data-toggle-vaccinations[^>]*>', content)
        assert toggle is not None
        assert 'type="button"' in toggle.group()
        assert 'hidden' in toggle.group()
        assert content.count('data-toggle-vaccinations') == 1
        assert content.count('js/pages/bulk-vaccinate.js') == 1
        assert content.index('data-toggle-vaccinations') < content.index('vaccination-list')
        assert "Odznacz wszystkie" in content
        assert not SowEventModel.objects.filter(event_type='VACCINATION').exists()
        assert not VaccinationCycleModel.objects.exists()

        save_response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': [
                vaccination_selection(plan, sow, date.today()),
            ],
        })

        assert save_response.status_code == 302
        assert "Zarejestrowano 1 szczepienie." in response_messages(save_response)
        event = SowEventModel.objects.get(sow=sow, event_type='VACCINATION')
        assert event.details['vaccine_name'] == 'Parwo'
        assert event.details['cycle_id'] == f"periodic_{plan.id}_{date.today().isoformat()}"
        assert event.details['scheduled_date'] == date.today().isoformat()
        assert event.vaccination_plan == plan
        assert VaccinationCycleModel.objects.filter(
            plan=plan,
            sow=sow,
            cycle_id=event.cycle_id,
            status=VaccinationCycleModel.STATUS_COMPLETED,
        ).exists()
        assert AuditLogModel.objects.filter(
            farm=setup_client.farm,
            action="CREATE",
            model_label="sows.SowEventModel",
            object_id=str(event.id),
        ).exists()

        refreshed_page = setup_client.get(reverse('bulk_vaccinate'))
        assert "Maciora VAC-1" not in refreshed_page.content.decode()

        duplicate_response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': [
                vaccination_selection(plan, sow, date.today()),
            ],
        })
        assert duplicate_response.status_code == 302
        assert "Ten cykl nie jest już aktywny dla tej maciory." in response_messages(
            duplicate_response
        )
        assert SowEventModel.objects.filter(sow=sow, event_type='VACCINATION').count() == 1

    def test_bulk_vaccinate_saves_selected_cycles_from_multiple_groups(self, setup_client):
        today = date.today()
        selections = []
        expected = set()
        for index, days_ago in enumerate((0, 1, 2), start=1):
            sow = SowModel.objects.create(
                ear_tag=f"MULTI-{index}",
                farm=setup_client.farm,
                entry_date=today - timedelta(days=90),
            )
            scheduled_date = today - timedelta(days=days_ago)
            plan = VaccinationPlanModel.objects.create(
                name=f"Szczepienie {index}",
                interval_value=1,
                interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
                schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
                first_due_date=scheduled_date,
                reminder_days_ahead=7,
                scope=VaccinationPlanModel.SCOPE_SELECTED,
                farm=setup_client.farm,
            )
            plan.selected_sows.add(sow)
            cycle_id = vaccination_cycle_id(plan.id, scheduled_date)
            selections.append(vaccination_selection(plan, sow, scheduled_date))
            expected.add((plan.id, sow.id, cycle_id, scheduled_date))

        panel = setup_client.get(reverse('bulk_vaccinate'))
        content = panel.content.decode()
        checkboxes = re.findall(r'<input\b[^>]*name="vaccination_selections"[^>]*>', content)
        assert panel.status_code == 200
        assert len(panel.context['vaccination_groups']) == 3
        assert len(checkboxes) == 3
        assert all('checked' in checkbox for checkbox in checkboxes)
        assert all('form="bulk-vaccination-form"' in checkbox for checkbox in checkboxes)
        assert content.count('data-toggle-vaccinations') == 1
        assert not SowEventModel.objects.filter(event_type='VACCINATION').exists()
        assert not VaccinationCycleModel.objects.exists()

        response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': selections,
        })

        assert response.status_code == 302
        assert "Zarejestrowano 3 szczepienia." in response_messages(response)
        events = SowEventModel.objects.filter(event_type='VACCINATION')
        assert events.count() == 3
        assert {
            (event.vaccination_plan_id, event.sow_id, event.cycle_id, event.scheduled_date)
            for event in events
        } == expected
        cycles = VaccinationCycleModel.objects.filter(
            status=VaccinationCycleModel.STATUS_COMPLETED,
        )
        assert cycles.count() == 3
        assert {
            (
                cycle.plan_id,
                cycle.sow_id,
                cycle.cycle_id,
                cycle.scheduled_date,
                cycle.completed_at,
            )
            for cycle in cycles
        } == {
            (plan_id, sow_id, cycle_id, scheduled_date, today)
            for plan_id, sow_id, cycle_id, scheduled_date in expected
        }
        assert AuditLogModel.objects.filter(
            farm=setup_client.farm,
            action="CREATE",
            model_label="sows.SowEventModel",
        ).count() == 3

        refreshed_page = setup_client.get(reverse('bulk_vaccinate'))
        refreshed_content = refreshed_page.content.decode()
        assert all(f"Maciora MULTI-{index}" not in refreshed_content for index in range(1, 4))

    def test_bulk_vaccinate_saves_only_checked_items(self, setup_client):
        today = date.today()
        selected_sow = SowModel.objects.create(
            ear_tag="CHECKED",
            farm=setup_client.farm,
            entry_date=today - timedelta(days=30),
        )
        unselected_sow = SowModel.objects.create(
            ear_tag="UNCHECKED",
            farm=setup_client.farm,
            entry_date=today - timedelta(days=30),
        )
        plan = VaccinationPlanModel.objects.create(
            name="Wybór częściowy",
            interval_value=1,
            interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
            schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
            first_due_date=today,
            reminder_days_ahead=7,
            farm=setup_client.farm,
        )

        response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': [
                vaccination_selection(plan, selected_sow, today),
            ],
        })

        assert response.status_code == 302
        assert SowEventModel.objects.filter(sow=selected_sow, event_type='VACCINATION').exists()
        assert not SowEventModel.objects.filter(sow=unselected_sow).exists()
        refreshed_content = setup_client.get(reverse('bulk_vaccinate')).content.decode()
        assert "Maciora CHECKED" not in refreshed_content
        assert "Maciora UNCHECKED" in refreshed_content

    def test_bulk_vaccinate_allows_one_sow_in_different_plans(self, setup_client):
        today = date.today()
        sow = SowModel.objects.create(
            ear_tag="TWO-PLANS",
            farm=setup_client.farm,
            entry_date=today - timedelta(days=30),
        )
        plans = [
            VaccinationPlanModel.objects.create(
                name=f"Plan maciory {index}",
                interval_value=1,
                interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
                schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
                first_due_date=today,
                reminder_days_ahead=7,
                scope=VaccinationPlanModel.SCOPE_SELECTED,
                farm=setup_client.farm,
            )
            for index in (1, 2)
        ]
        for plan in plans:
            plan.selected_sows.add(sow)

        response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': [
                vaccination_selection(plan, sow, today)
                for plan in plans
            ],
        })

        assert response.status_code == 302
        assert "Zarejestrowano 2 szczepienia." in response_messages(response)
        assert SowEventModel.objects.filter(
            sow=sow,
            event_type='VACCINATION',
        ).count() == 2
        assert VaccinationCycleModel.objects.filter(sow=sow).count() == 2

    def test_bulk_vaccinate_without_selection_or_with_invalid_identifier_saves_nothing(
        self,
        setup_client,
    ):
        empty_response = setup_client.post(reverse('bulk_vaccinate'), {})

        assert empty_response.status_code == 302
        assert "Nie zaznaczono żadnego szczepienia." in response_messages(empty_response)
        assert not SowEventModel.objects.filter(event_type='VACCINATION').exists()

        invalid_response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': ['niepoprawny-identyfikator'],
        })

        assert invalid_response.status_code == 302
        assert any(
            "Nieprawidłowy identyfikator szczepienia." in message
            for message in response_messages(invalid_response)
        )
        assert not SowEventModel.objects.filter(event_type='VACCINATION').exists()

    def test_bulk_vaccinate_empty_panel_has_no_selection_actions(self, setup_client):
        response = setup_client.get(reverse('bulk_vaccinate'))

        assert response.status_code == 200
        content = response.content.decode()
        assert "Brak szczepień oczekujących na potwierdzenie." in content
        assert 'data-toggle-vaccinations' not in content
        assert 'id="bulk-vaccination-form"' not in content
        assert 'name="vaccination_selections"' not in content

    @pytest.mark.parametrize('endpoint', ['skip_vaccination', 'exclude_sow_from_vaccination'])
    @pytest.mark.parametrize('scope', [VaccinationPlanModel.SCOPE_ALL, VaccinationPlanModel.SCOPE_SELECTED])
    def test_bulk_vaccinate_individual_actions_do_not_record_checked_items(
        self, setup_client, endpoint, scope,
    ):
        today = date.today()
        sow, other_sow = [
            SowModel.objects.create(
                ear_tag=ear_tag, farm=setup_client.farm,
                entry_date=today - timedelta(days=30),
            )
            for ear_tag in ('INDIVIDUAL', 'STILL-PENDING')
        ]
        plan = VaccinationPlanModel.objects.create(
            name="Oddzielne operacje", farm=setup_client.farm, scope=scope,
            interval_value=1, interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
            schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
            first_due_date=today, reminder_days_ahead=7,
        )
        if scope == VaccinationPlanModel.SCOPE_SELECTED:
            plan.selected_sows.add(sow, other_sow)

        response = setup_client.post(reverse(endpoint), {
            'plan_id': plan.id,
            'sow_id': sow.id,
            'cycle_id': vaccination_cycle_id(plan.id, today),
            'scheduled_date': today.isoformat(),
        })

        assert response.status_code == 302
        assert not SowEventModel.objects.filter(event_type='VACCINATION').exists()
        assert not VaccinationCycleModel.objects.filter(sow=other_sow).exists()
        plan.refresh_from_db()
        assert plan.is_active
        if endpoint == 'skip_vaccination':
            cycle = VaccinationCycleModel.objects.get(sow=sow, plan=plan)
            assert cycle.status == VaccinationCycleModel.STATUS_SKIPPED
            assert cycle.scheduled_date == today
            assert not plan.excluded_sows.filter(pk=sow.pk).exists()
            model_label, action = 'sows.VaccinationCycleModel', 'CREATE'
        else:
            assert not VaccinationCycleModel.objects.exists()
            if scope == VaccinationPlanModel.SCOPE_ALL:
                assert plan.excluded_sows.filter(pk=sow.pk).exists()
            else:
                assert not plan.selected_sows.filter(pk=sow.pk).exists()
                assert plan.selected_sows.filter(pk=other_sow.pk).exists()
            model_label, action = 'sows.VaccinationPlanModel', 'UPDATE'
        assert AuditLogModel.objects.filter(
            farm=setup_client.farm, model_label=model_label, action=action,
        ).exists()
        content = setup_client.get(reverse('bulk_vaccinate')).content.decode()
        assert "Maciora INDIVIDUAL" not in content
        assert "Maciora STILL-PENDING" in content

    def test_bulk_vaccinate_rejects_two_cycles_of_the_same_plan_and_sow(self, setup_client):
        today = date.today()
        sow = SowModel.objects.create(
            ear_tag="DUPLICATE-CYCLE",
            farm=setup_client.farm,
            entry_date=today - timedelta(days=30),
        )
        plan = VaccinationPlanModel.objects.create(
            name="Plan z podwójnym cyklem",
            interval_value=1,
            interval_unit=VaccinationPlanModel.INTERVAL_DAYS,
            schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
            first_due_date=today,
            reminder_days_ahead=7,
            farm=setup_client.farm,
        )

        response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': [
                vaccination_selection(plan, sow, today),
                vaccination_selection(plan, sow, today + timedelta(days=1)),
            ],
        })

        assert response.status_code == 302
        assert any(
            "Wybrano więcej niż jeden cykl tego samego planu" in message
            for message in response_messages(response)
        )
        assert not SowEventModel.objects.filter(sow=sow, event_type='VACCINATION').exists()
        assert not VaccinationCycleModel.objects.filter(plan=plan, sow=sow).exists()

    def test_bulk_vaccinate_rolls_back_all_items_when_one_cycle_is_stale(self, setup_client):
        today = date.today()
        sows = [
            SowModel.objects.create(
                ear_tag=f"STALE-{index}",
                farm=setup_client.farm,
                entry_date=today - timedelta(days=30),
            )
            for index in (1, 2)
        ]
        plans = []
        for index, sow in enumerate(sows, start=1):
            plan = VaccinationPlanModel.objects.create(
                name=f"Plan nieaktualny {index}",
                interval_value=1,
                interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
                schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
                first_due_date=today,
                reminder_days_ahead=7,
                scope=VaccinationPlanModel.SCOPE_SELECTED,
                farm=setup_client.farm,
            )
            plan.selected_sows.add(sow)
            plans.append(plan)

        stale_cycle_id = vaccination_cycle_id(plans[1].id, today)
        VaccinationCycleModel.objects.create(
            plan=plans[1],
            sow=sows[1],
            cycle_id=stale_cycle_id,
            scheduled_date=today,
            status=VaccinationCycleModel.STATUS_SKIPPED,
            skipped_at=today,
        )

        response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': [
                vaccination_selection(plans[0], sows[0], today),
                vaccination_selection(plans[1], sows[1], today),
            ],
        })

        assert response.status_code == 302
        assert "Ten cykl nie jest już aktywny dla tej maciory." in response_messages(response)
        assert not SowEventModel.objects.filter(event_type='VACCINATION').exists()
        assert not VaccinationCycleModel.objects.filter(plan=plans[0], sow=sows[0]).exists()
        assert VaccinationCycleModel.objects.filter(
            plan=plans[1],
            sow=sows[1],
            status=VaccinationCycleModel.STATUS_SKIPPED,
        ).exists()

    def test_bulk_vaccinate_rejects_foreign_farm_cycle_atomically(self, setup_client):
        today = date.today()
        own_sow = SowModel.objects.create(
            ear_tag="OWN-CYCLE",
            farm=setup_client.farm,
            entry_date=today - timedelta(days=30),
        )
        own_plan = VaccinationPlanModel.objects.create(
            name="Własny plan",
            interval_value=1,
            interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
            schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
            first_due_date=today,
            reminder_days_ahead=7,
            farm=setup_client.farm,
        )
        other_user = User.objects.create_user(username="foreign-vaccination-owner")
        other_farm = get_or_create_user_farm(other_user)
        foreign_sow = SowModel.objects.create(
            ear_tag="FOREIGN-CYCLE",
            farm=other_farm,
            entry_date=today - timedelta(days=30),
        )
        foreign_plan = VaccinationPlanModel.objects.create(
            name="Obcy plan",
            interval_value=1,
            interval_unit=VaccinationPlanModel.INTERVAL_MONTHS,
            schedule_mode=VaccinationPlanModel.SCHEDULE_FIXED,
            first_due_date=today,
            reminder_days_ahead=7,
            farm=other_farm,
        )

        response = setup_client.post(reverse('bulk_vaccinate'), {
            'vaccination_selections': [
                vaccination_selection(own_plan, own_sow, today),
                vaccination_selection(foreign_plan, foreign_sow, today),
            ],
        })

        assert response.status_code == 302
        assert "Lista szczepień zmieniła się" in response_messages(response)[0]
        assert not SowEventModel.objects.filter(
            sow__in=(own_sow, foreign_sow),
            event_type='VACCINATION',
        ).exists()
        assert not VaccinationCycleModel.objects.filter(
            sow__in=(own_sow, foreign_sow),
        ).exists()

    def test_archive_and_archived_sows_views(self, setup_client):
        sow = SowModel.objects.create(ear_tag="ARCHIVE-ME", farm=setup_client.farm)

        archive_response = setup_client.post(reverse('delete_sow', args=[sow.id]), {'archive': 'on'})
        assert archive_response.status_code == 302
        assert "Maciora została zarchiwizowana." in response_messages(archive_response)
        sow.refresh_from_db()
        assert sow.is_archived is True
        assert sow.archived_at is not None

        archived_response = setup_client.get(reverse('archived_sows'))
        assert archived_response.status_code == 200

    def test_general_statistics_view_handles_invalid_months(self, setup_client):
        response = setup_client.get(reverse('general_statistics'), {
            'metric': 'born_alive',
            'months': 'not-a-number',
            'order': 'asc',
        })

        assert response.status_code == 200

    def test_general_statistics_chart_data_is_valid_json(self, setup_client):
        sow = SowModel.objects.create(ear_tag='CHART-1', farm=setup_client.farm)
        SowEventModel.objects.create(
            sow=sow,
            event_type='FARROWING',
            event_date=date.today(),
            details={'born_alive': 12},
        )

        response = setup_client.get(reverse('general_statistics'), {'period': 'all'})
        html = response.content.decode()
        labels_match = re.search(
            r'<script id="trend-chart-labels" type="application/json">(.*?)</script>',
            html,
        )
        values_match = re.search(
            r'<script id="trend-chart-values" type="application/json">(.*?)</script>',
            html,
        )

        assert response.status_code == 200
        assert labels_match is not None
        assert values_match is not None
        assert json.loads(labels_match.group(1)) == [date.today().strftime('%Y-%m')]
        assert json.loads(values_match.group(1)) == [12]

    def test_unauthenticated_user_redirected(self, client):
        # Bez logowania powinno wyrzucić 302 (do strony logowania)
        url = reverse('dashboard')
        response = client.get(url)
        assert response.status_code == 302

    def test_dashboard_shows_only_current_farm_sows(self, setup_client):
        other_user = User.objects.create_user(username='other-sows', password='password')
        other_farm = get_or_create_user_farm(other_user)

        SowModel.objects.create(ear_tag="OWN-1", farm=setup_client.farm)
        SowModel.objects.create(ear_tag="OTHER-1", farm=other_farm)

        response = setup_client.get(reverse('dashboard'))

        assert response.status_code == 200
        assert "OWN-1" in response.content.decode()
        assert "OTHER-1" not in response.content.decode()

    def test_dashboard_renders_more_than_first_page_of_sows(self, setup_client):
        for index in range(15):
            SowModel.objects.create(ear_tag=f"PAGE-{index:02d}", farm=setup_client.farm)

        response = setup_client.get(reverse('dashboard'))
        content = response.content.decode()

        assert response.status_code == 200
        assert "PAGE-00" in content
        assert "PAGE-14" in content

    def test_single_bulk_event_mode_has_only_one_row_without_add_button(self, setup_client):
        response = setup_client.get(f"{reverse('bulk_sow_events')}?rows=1")
        content = response.content.decode()

        assert response.status_code == 200
        assert 'id="add-bulk-event-row"' not in content
        assert 'name="events-TOTAL_FORMS" value="1"' in content
        assert "Jeden wpis" in content
        assert "Zapisz zdarzenie" in content

    def test_bulk_event_form_has_mobile_cards_and_accessible_copy_action(self, setup_client):
        response = setup_client.get(reverse('bulk_sow_events'))
        content = response.content.decode()

        assert response.status_code == 200
        assert "bulk-event-form-cards" in content
        assert 'data-label="Numer maciory"' in content
        assert 'data-event-field="PREGNANCY_CHECK"' in content
        assert 'aria-label="Skopiuj maciorę z poprzedniego wiersza"' in content
        assert "Wiele wpisów" in content
        assert "Zapisz zdarzenia" in content

    def test_vaccination_plan_form_has_schedule_preview_and_scalable_selection(self, setup_client):
        SowModel.objects.create(ear_tag="FILTER-1", farm=setup_client.farm)

        response = setup_client.get(reverse('add_vaccination_plan'))
        content = response.content.decode()

        assert response.status_code == 200
        assert "Dodaj plan szczepień" in content
        assert "Podgląd harmonogramu" in content
        assert "Wyszukaj numer kolczyka" in content
        assert "Zaznacz wszystkie widoczne" in content
        assert "Odznacz wszystkie" in content
        assert "Wybrano: 0" in content
        assert "FILTER-1" in content

    def test_bulk_sow_events_view_creates_valid_events(self, setup_client):
        sow = SowModel.objects.create(ear_tag="BULK-1", farm=setup_client.farm)

        response = setup_client.post(reverse('bulk_sow_events'), {
            'events-TOTAL_FORMS': '1',
            'events-INITIAL_FORMS': '0',
            'events-MIN_NUM_FORMS': '0',
            'events-MAX_NUM_FORMS': '1000',
            'events-0-sow_ear_tag': sow.ear_tag,
            'events-0-event_type': 'INSEMINATION',
            'events-0-event_date': sow.entry_date.isoformat(),
            'events-0-technician': 'Jan',
        })

        assert response.status_code == 302
        assert SowEventModel.objects.filter(
            sow=sow,
            event_type='INSEMINATION',
            details={'technician': 'Jan'},
        ).exists()

    def test_repeated_bulk_event_submission_creates_only_one_event(self, setup_client):
        sow = SowModel.objects.create(ear_tag="BULK-ONCE", farm=setup_client.farm)
        data = {
            'submission_token': str(uuid4()),
            'events-TOTAL_FORMS': '1',
            'events-INITIAL_FORMS': '0',
            'events-MIN_NUM_FORMS': '0',
            'events-MAX_NUM_FORMS': '1000',
            'events-0-sow_ear_tag': sow.ear_tag,
            'events-0-event_type': 'INSEMINATION',
            'events-0-event_date': sow.entry_date.isoformat(),
            'events-0-technician': 'Jan',
        }

        first = setup_client.post(reverse('bulk_sow_events'), data)
        second = setup_client.post(reverse('bulk_sow_events'), data)

        assert first.status_code == second.status_code == 302
        assert SowEventModel.objects.filter(sow=sow, event_type='INSEMINATION').count() == 1
        assert AuditLogModel.objects.filter(
            farm=setup_client.farm,
            action="CREATE",
            model_label="sows.SowEventModel",
        ).count() == 1

    def test_bulk_sow_events_view_blocks_invalid_cycle_event(self, setup_client):
        sow = SowModel.objects.create(ear_tag="BULK-BLOCK", farm=setup_client.farm)

        response = setup_client.post(reverse('bulk_sow_events'), {
            'events-TOTAL_FORMS': '1',
            'events-INITIAL_FORMS': '0',
            'events-MIN_NUM_FORMS': '0',
            'events-MAX_NUM_FORMS': '1000',
            'events-0-sow_ear_tag': sow.ear_tag,
            'events-0-event_type': 'FARROWING',
            'events-0-event_date': '2026-06-20',
            'events-0-born_alive': '10',
            'events-0-born_dead': '1',
        })

        assert response.status_code == 200
        assert not SowEventModel.objects.filter(sow=sow, event_type='FARROWING').exists()

    def test_bulk_sow_events_view_blocks_out_of_order_rows_for_same_sow(self, setup_client):
        sow = SowModel.objects.create(ear_tag="BULK-ORDER", farm=setup_client.farm)

        response = setup_client.post(reverse('bulk_sow_events'), {
            'events-TOTAL_FORMS': '2',
            'events-INITIAL_FORMS': '0',
            'events-MIN_NUM_FORMS': '0',
            'events-MAX_NUM_FORMS': '1000',
            'events-0-sow_ear_tag': sow.ear_tag,
            'events-0-event_type': 'INSEMINATION',
            'events-0-event_date': '2026-06-20',
            'events-0-technician': 'Jan',
            'events-1-sow_ear_tag': sow.ear_tag,
            'events-1-event_type': 'INSEMINATION',
            'events-1-event_date': '2026-06-19',
            'events-1-technician': 'Jan',
        })

        assert response.status_code == 200
        assert "chronologicznie od góry do dołu" in response.content.decode()
        assert not SowEventModel.objects.filter(sow=sow).exists()

    def test_add_miscarriage_event_only_for_pregnant_sow(self, setup_client):
        pregnant_sow = SowModel.objects.create(ear_tag="MISC-PREG", farm=setup_client.farm)
        SowEventModel.objects.create(
            sow=pregnant_sow,
            event_type='INSEMINATION',
            event_date=date.today() - timedelta(days=40),
            details={'technician': 'Jan'},
        )
        SowEventModel.objects.create(
            sow=pregnant_sow,
            event_type='PREGNANCY_CHECK',
            event_date=date.today() - timedelta(days=10),
            details={'result': 'TAK'},
        )

        response = setup_client.post(reverse('add_event', args=[pregnant_sow.id]), {
            'event_type': 'MISCARRIAGE',
            'event_date': date.today().isoformat(),
        })

        assert response.status_code == 302
        miscarriage = SowEventModel.objects.get(sow=pregnant_sow, event_type='MISCARRIAGE')
        assert miscarriage.details == {}
        assert miscarriage.created_at is not None
        assert SowRepository(farm=setup_client.farm).get_sow_by_id(pregnant_sow.id).status == 'IDLE'

        idle_sow = SowModel.objects.create(ear_tag="MISC-IDLE", farm=setup_client.farm)
        blocked_response = setup_client.post(reverse('add_event', args=[idle_sow.id]), {
            'event_type': 'MISCARRIAGE',
            'event_date': date.today().isoformat(),
        })

        assert blocked_response.status_code == 200
        assert not SowEventModel.objects.filter(sow=idle_sow, event_type='MISCARRIAGE').exists()

    def test_report_sow_mortality_archives_sow_and_keeps_history(self, setup_client):
        sow = SowModel.objects.create(ear_tag="DEAD-SOW", farm=setup_client.farm)
        event = SowEventModel.objects.create(
            sow=sow,
            event_type='INSEMINATION',
            event_date=date.today() - timedelta(days=20),
            details={'technician': 'Jan'},
        )

        response = setup_client.post(reverse('report_mortality'), {
            'mortality_type': 'sow',
            'sow': str(sow.id),
            'mortality_date': date.today().isoformat(),
            'quantity': '99',
            'reason': 'Nagły upadek',
            'note': 'Notatka testowa',
        })

        assert response.status_code == 302
        report = MortalityReportModel.objects.get(farm=setup_client.farm)
        assert report.sow == sow
        assert report.quantity == 1
        sow.refresh_from_db()
        assert sow.is_archived is True
        assert sow.archive_reason == SowModel.ARCHIVE_REASON_DEATH
        assert sow.death_date == date.today()
        assert sow.death_note == 'Notatka testowa'
        assert SowEventModel.objects.filter(id=event.id, sow=sow).exists()
        assert AuditLogModel.objects.filter(
            farm=setup_client.farm,
            action='CREATE',
            model_label='sows.MortalityReportModel',
        ).exists()
        assert AuditLogModel.objects.filter(
            farm=setup_client.farm,
            action='ARCHIVE',
            object_id=str(sow.id),
            metadata__archive_reason=SowModel.ARCHIVE_REASON_DEATH,
        ).exists()

    def test_report_mortality_form_uses_sow_number_suggestions_and_visible_quantity(self, setup_client):
        sow = SowModel.objects.create(ear_tag="1234", farm=setup_client.farm)
        SowModel.objects.create(ear_tag="1290", farm=setup_client.farm)
        other_user = User.objects.create_user(username='mortality-suggest-other', password='password')
        other_farm = get_or_create_user_farm(other_user)
        SowModel.objects.create(ear_tag="1255", farm=other_farm)

        response = setup_client.get(reverse('report_mortality'), {'mortality_type': 'sow'})
        content = response.content.decode()

        assert response.status_code == 200
        assert 'list="mortality-sow-options"' in content
        assert 'value="1234"' in content
        assert 'value="1290"' in content
        assert 'value="1255"' not in content
        assert 'id="sec_mortality_quantity" class="form-section dynamic-form-section"' in content
        assert 'id="id_quantity"' in content

        save_response = setup_client.post(reverse('report_mortality'), {
            'mortality_type': 'sow',
            'sow': '1234',
            'mortality_date': date.today().isoformat(),
            'reason': 'Nagły upadek',
        })

        assert save_response.status_code == 302
        report = MortalityReportModel.objects.get(farm=setup_client.farm)
        assert report.sow == sow
        assert report.quantity == 1

    def test_report_sow_mortality_blocks_archived_and_foreign_sows(self, setup_client):
        archived_sow = SowModel.objects.create(
            ear_tag="DEAD-ARCHIVED",
            farm=setup_client.farm,
            is_archived=True,
        )
        other_user = User.objects.create_user(username='mortality-other', password='password')
        other_farm = get_or_create_user_farm(other_user)
        foreign_sow = SowModel.objects.create(ear_tag="DEAD-FOREIGN", farm=other_farm)

        archived_response = setup_client.post(reverse('report_mortality'), {
            'mortality_type': 'sow',
            'sow': str(archived_sow.id),
            'mortality_date': date.today().isoformat(),
        })
        foreign_response = setup_client.post(reverse('report_mortality'), {
            'mortality_type': 'sow',
            'sow': str(foreign_sow.id),
            'mortality_date': date.today().isoformat(),
        })

        assert archived_response.status_code == 200
        assert foreign_response.status_code == 200
        assert not MortalityReportModel.objects.filter(farm=setup_client.farm).exists()
        foreign_sow.refresh_from_db()
        assert foreign_sow.is_archived is False

    def test_report_post_weaning_mortality_validates_quantity_and_future_date(self, setup_client):
        valid_response = setup_client.post(reverse('report_mortality'), {
            'mortality_type': MortalityReportModel.TYPE_PIGLET,
            'mortality_date': date.today().isoformat(),
            'quantity': '3',
            'reason': 'Choroba',
        })

        assert valid_response.status_code == 302
        report = MortalityReportModel.objects.get(farm=setup_client.farm)
        assert report.mortality_type == MortalityReportModel.TYPE_PIGLET
        assert report.sow is None
        assert report.quantity == 3

        invalid_response = setup_client.post(reverse('report_mortality'), {
            'mortality_type': MortalityReportModel.TYPE_PIGLET,
            'mortality_date': (date.today() + timedelta(days=1)).isoformat(),
            'quantity': '0',
        })

        assert invalid_response.status_code == 200
        assert MortalityReportModel.objects.filter(farm=setup_client.farm).count() == 1

    def test_mortality_list_is_farm_scoped_and_shows_post_weaning_stock(self, setup_client):
        own_sow = SowModel.objects.create(ear_tag="OWN-WEAN", farm=setup_client.farm)
        SowEventModel.objects.create(
            sow=own_sow,
            event_type='WEANING',
            event_date=date.today(),
            details={'count': 10},
        )
        MortalityReportModel.objects.create(
            farm=setup_client.farm,
            mortality_type=MortalityReportModel.TYPE_POST_WEANING,
            mortality_date=date.today(),
            quantity=2,
            reason='Widoczne',
        )

        other_user = User.objects.create_user(username='mortality-list-other', password='password')
        other_farm = get_or_create_user_farm(other_user)
        other_sow = SowModel.objects.create(ear_tag="OTHER-WEAN", farm=other_farm)
        SowEventModel.objects.create(
            sow=other_sow,
            event_type='WEANING',
            event_date=date.today(),
            details={'count': 20},
        )
        MortalityReportModel.objects.create(
            farm=other_farm,
            mortality_type=MortalityReportModel.TYPE_POST_WEANING,
            mortality_date=date.today(),
            quantity=5,
            reason='Ukryte',
        )

        response = setup_client.get(reverse('mortality_list'))
        content = response.content.decode()

        assert response.status_code == 200
        assert "Widoczne" in content
        assert "Ukryte" not in content
        assert response.context['post_weaning_stock'] == {
            'weaned_total': 10,
            'mortality_total': 2,
            'current_stock': 8,
        }
