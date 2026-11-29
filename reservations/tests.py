from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta

from equipment.models import Category, Equipment
from .models import BorrowReservation

User = get_user_model()


class BorrowReservationHardeningTests(TestCase):
    def setUp(self):
        self.client = Client()

        # Users
        self.student1 = User.objects.create_user(
            username='student_juan',
            email='juan@university.edu',
            password='TestPassword123!',
            role=User.Role.STUDENT,
            first_name='Juan',
            last_name='Dela Cruz',
            student_id='2024-IT-0142'
        )
        self.student2 = User.objects.create_user(
            username='student_maria',
            email='maria@university.edu',
            password='TestPassword123!',
            role=User.Role.STUDENT,
            first_name='Maria',
            last_name='Clara',
            student_id='2024-IT-0999'
        )
        self.custodian = User.objects.create_user(
            username='custodian_staff',
            email='staff@university.edu',
            password='TestPassword123!',
            role=User.Role.CUSTODIAN,
            first_name='Lab',
            last_name='Custodian'
        )

        # Category and Equipment
        self.cat = Category.objects.create(name='IoT Kits', icon='fa-microchip')
        self.item = Equipment.objects.create(
            name='Arduino Uno Starter Kit',
            asset_code='EQ-ARD-999',
            category=self.cat,
            total_quantity=5,
            available_quantity=5,
            condition=Equipment.Condition.OPERATIONAL
        )

    # --------------------------------------------------------------------------
    # 1. Valid Input
    # --------------------------------------------------------------------------
    def test_student_can_create_reservation(self):
        """Valid reservation is saved and user is redirected to Digital Pass."""
        self.client.force_login(self.student1)
        today = timezone.now().date()
        data = {
            'equipment': self.item.id,
            'quantity': 2,
            'start_date': today,
            'expected_return_date': today + timedelta(days=3),
            'purpose': 'CSIT327 Lab Practical #1',
        }
        response = self.client.post(reverse('reservation_create'), data)
        created = BorrowReservation.objects.filter(borrower=self.student1).first()
        self.assertIsNotNone(created)
        self.assertEqual(created.status, BorrowReservation.Status.PENDING)
        self.assertEqual(created.quantity, 2)
        self.assertRedirects(response, reverse('reservation_detail', kwargs={'pk': created.pk}))

    # --------------------------------------------------------------------------
    # 2. Invalid Input: Exceeding Stock
    # --------------------------------------------------------------------------
    def test_reservation_stock_validation(self):
        """Cannot request more than available equipment units."""
        self.client.force_login(self.student1)
        today = timezone.now().date()
        data = {
            'equipment': self.item.id,
            'quantity': 10,  # Only 5 available!
            'start_date': today,
            'expected_return_date': today + timedelta(days=2),
            'purpose': 'Invalid stock request',
        }
        response = self.client.post(reverse('reservation_create'), data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'quantity', 'Requested quantity (10) exceeds available stock (5 unit(s)).')

    # --------------------------------------------------------------------------
    # 3. Invalid Input: Exceeding 7-Day Limit
    # --------------------------------------------------------------------------
    def test_reservation_max_7_days_validation(self):
        """Borrowing duration cannot exceed 7 calendar days."""
        self.client.force_login(self.student1)
        today = timezone.now().date()
        data = {
            'equipment': self.item.id,
            'quantity': 1,
            'start_date': today,
            'expected_return_date': today + timedelta(days=14),  # Exceeds 7 days!
            'purpose': 'Too long loan request',
        }
        response = self.client.post(reverse('reservation_create'), data)
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'expected_return_date', 'Borrowing period cannot exceed the 7-day maximum laboratory loan policy.')

    # --------------------------------------------------------------------------
    # 4. Business Rule: Student Concurrent Quota (Max 3 Items)
    # --------------------------------------------------------------------------
    def test_reservation_quota_limit_3_items(self):
        """Student cannot have more than 3 active or pending reservations concurrently."""
        today = timezone.now().date()
        for i in range(3):
            item_extra = Equipment.objects.create(
                name=f'Extra Item {i}',
                asset_code=f'EQ-EXT-{i}',
                category=self.cat,
                total_quantity=2,
                available_quantity=2
            )
            BorrowReservation.objects.create(
                borrower=self.student1,
                equipment=item_extra,
                quantity=1,
                purpose=f'Active loan {i}',
                start_date=today,
                expected_return_date=today + timedelta(days=2),
                status=BorrowReservation.Status.PENDING
            )

        self.client.force_login(self.student1)
        data = {
            'equipment': self.item.id,
            'quantity': 1,
            'start_date': today,
            'expected_return_date': today + timedelta(days=2),
            'purpose': '4th attempt',
        }
        response = self.client.post(reverse('reservation_create'), data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue('Quota limit reached' in str(response.context['form'].non_field_errors()))

    # --------------------------------------------------------------------------
    # 5. Business Rule: Double-Booking Prevention
    # --------------------------------------------------------------------------
    def test_double_booking_same_equipment_rejected(self):
        """Student cannot submit duplicate requests for the same equipment while one is active."""
        today = timezone.now().date()
        BorrowReservation.objects.create(
            borrower=self.student1,
            equipment=self.item,
            quantity=1,
            purpose='First active loan',
            start_date=today,
            expected_return_date=today + timedelta(days=2),
            status=BorrowReservation.Status.PENDING
        )

        self.client.force_login(self.student1)
        data = {
            'equipment': self.item.id,
            'quantity': 1,
            'start_date': today,
            'expected_return_date': today + timedelta(days=2),
            'purpose': 'Duplicate request attempt',
        }
        response = self.client.post(reverse('reservation_create'), data)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].has_error('equipment'))
        self.assertTrue('Duplicate request' in str(response.context['form'].errors['equipment']))

    # --------------------------------------------------------------------------
    # 6. Login Required
    # --------------------------------------------------------------------------
    def test_unauthenticated_user_redirected_to_login(self):
        """Unauthenticated requests to core views are redirected to login."""
        response = self.client.get(reverse('reservation_create'))
        self.assertEqual(response.status_code, 302)
        self.assertTrue('/login/' in response.url)

        response = self.client.get(reverse('my_reservations'))
        self.assertEqual(response.status_code, 302)
        self.assertTrue('/login/' in response.url)

    # --------------------------------------------------------------------------
    # 7. Blocked Access to Another User's Record
    # --------------------------------------------------------------------------
    def test_student_cannot_view_other_student_reservation(self):
        """Privacy: Student 2 cannot access Student 1's digital pass."""
        today = timezone.now().date()
        res = BorrowReservation.objects.create(
            borrower=self.student1,
            equipment=self.item,
            quantity=1,
            purpose='Juan private request',
            start_date=today,
            expected_return_date=today + timedelta(days=2)
        )
        self.client.force_login(self.student2)
        response = self.client.get(reverse('reservation_detail', kwargs={'pk': res.pk}))
        # Denied and redirected to Student 2's own reservations
        self.assertRedirects(response, reverse('my_reservations'))

    def test_student_cannot_edit_other_student_reservation(self):
        """Student 2 cannot edit Student 1's pending reservation."""
        today = timezone.now().date()
        res = BorrowReservation.objects.create(
            borrower=self.student1,
            equipment=self.item,
            quantity=1,
            purpose='Original request',
            start_date=today,
            expected_return_date=today + timedelta(days=2),
            status=BorrowReservation.Status.PENDING
        )
        self.client.force_login(self.student2)
        response = self.client.get(reverse('reservation_update', kwargs={'pk': res.pk}))
        self.assertRedirects(response, reverse('my_reservations'))

    # --------------------------------------------------------------------------
    # 8. Role Enforcement: Students Blocked from Custodian Queue
    # --------------------------------------------------------------------------
    def test_student_cannot_access_custodian_queue(self):
        """Students attempting to access custodian queues are redirected with warning."""
        self.client.force_login(self.student1)
        response = self.client.get(reverse('custodian_queue'))
        self.assertRedirects(response, reverse('student_dashboard'))

    # --------------------------------------------------------------------------
    # 9. POST-Only Enforcement on State-Changing Actions
    # --------------------------------------------------------------------------
    def test_state_transitions_reject_get_requests(self):
        """Approve and Issue endpoints must reject GET requests with 405 Method Not Allowed."""
        today = timezone.now().date()
        res = BorrowReservation.objects.create(
            borrower=self.student1,
            equipment=self.item,
            quantity=1,
            purpose='Test GET rejection',
            start_date=today,
            expected_return_date=today + timedelta(days=2),
            status=BorrowReservation.Status.PENDING
        )
        self.client.force_login(self.custodian)

        # GET on approve is rejected
        response = self.client.get(reverse('custodian_approve', kwargs={'pk': res.pk}))
        self.assertEqual(response.status_code, 405)

        # GET on issue is rejected
        res.status = BorrowReservation.Status.APPROVED
        res.save()
        response = self.client.get(reverse('custodian_issue', kwargs={'pk': res.pk}))
        self.assertEqual(response.status_code, 405)

    # --------------------------------------------------------------------------
    # 10. Atomic Handover, Stock Synchronization & Return Inspection
    # --------------------------------------------------------------------------
    def test_custodian_approval_and_issue_workflow(self):
        """Full end-to-end approval, handover, stock deduction, and return flow."""
        today = timezone.now().date()
        res = BorrowReservation.objects.create(
            borrower=self.student1,
            equipment=self.item,
            quantity=2,
            purpose='Hardware Testing Session',
            start_date=today,
            expected_return_date=today + timedelta(days=2),
            status=BorrowReservation.Status.PENDING
        )

        self.client.force_login(self.custodian)

        # 1. Approve (POST-only)
        response = self.client.post(reverse('custodian_approve', kwargs={'pk': res.pk}))
        self.assertRedirects(response, reverse('custodian_queue'))
        res.refresh_from_db()
        self.assertEqual(res.status, BorrowReservation.Status.APPROVED)

        # 2. Handover / Issue (POST-only, deducts stock atomically)
        initial_stock = self.item.available_quantity
        response = self.client.post(reverse('custodian_issue', kwargs={'pk': res.pk}))
        self.assertRedirects(response, reverse('custodian_queue'))
        res.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(res.status, BorrowReservation.Status.ISSUED)
        self.assertEqual(self.item.available_quantity, initial_stock - 2)

        # 3. Process Return (restores stock)
        return_data = {
            'return_condition': BorrowReservation.Condition.OPERATIONAL,
            'custodian_remarks': 'All parts verified intact by lab technician.',
        }
        response = self.client.post(reverse('custodian_return', kwargs={'pk': res.pk}), return_data)
        self.assertRedirects(response, reverse('custodian_queue'))
        res.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(res.status, BorrowReservation.Status.RETURNED)
        self.assertEqual(res.return_condition, BorrowReservation.Condition.OPERATIONAL)
        self.assertEqual(self.item.available_quantity, initial_stock)
        self.assertEqual(res.inspected_by, self.custodian)
        self.assertIsNotNone(res.actual_return_date)

    # --------------------------------------------------------------------------
    # 11. Concurrency: Prevent Negative Stock at Handover Time
    # --------------------------------------------------------------------------
    def test_handover_blocked_if_stock_depleted(self):
        """Handover is blocked if available units dropped below requested quantity before handover."""
        today = timezone.now().date()
        res = BorrowReservation.objects.create(
            borrower=self.student1,
            equipment=self.item,
            quantity=3,
            purpose='Late handover attempt',
            start_date=today,
            expected_return_date=today + timedelta(days=2),
            status=BorrowReservation.Status.APPROVED
        )
        # Simulate stock depletion by another loan
        self.item.available_quantity = 1
        self.item.save()

        self.client.force_login(self.custodian)
        response = self.client.post(reverse('custodian_issue', kwargs={'pk': res.pk}))
        self.assertRedirects(response, reverse('custodian_queue'))
        res.refresh_from_db()
        # Must not have been issued
        self.assertEqual(res.status, BorrowReservation.Status.APPROVED)
        self.assertEqual(self.item.available_quantity, 1)

    # --------------------------------------------------------------------------
    # 12. Invalid Primary Key Handled Gracefully with 404
    # --------------------------------------------------------------------------
    def test_invalid_reservation_id_returns_404(self):
        """Accessing a non-existent reservation PK returns a clean 404."""
        self.client.force_login(self.student1)
        response = self.client.get(reverse('reservation_detail', kwargs={'pk': 999999}))
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')

    # --------------------------------------------------------------------------
    # 13. Student Cancel Reservation
    # --------------------------------------------------------------------------
    def test_student_can_cancel_pending_reservation(self):
        today = timezone.now().date()
        res = BorrowReservation.objects.create(
            borrower=self.student1,
            equipment=self.item,
            quantity=1,
            purpose='To be cancelled',
            start_date=today,
            expected_return_date=today + timedelta(days=2),
            status=BorrowReservation.Status.PENDING
        )
        self.client.force_login(self.student1)
        response = self.client.post(reverse('reservation_cancel', kwargs={'pk': res.pk}))
        self.assertRedirects(response, reverse('my_reservations'))
        res.refresh_from_db()
        self.assertEqual(res.status, BorrowReservation.Status.CANCELLED)
