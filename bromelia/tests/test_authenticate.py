#MagicMock creates fake objects so we don't need real HTTP requests or user objects
#patch temporarily replaces real objects or methods with mocks
#timedelta adds or subtracts time, which we use to simulate OTP expiry
#fields	provides odoo's field utilities, including the current date and time
#transactionCase odoo provided class used to create test cases
#Imports custom Bromelia main.py controller module

from unittest.mock import MagicMock, patch
from datetime import timedelta
from odoo import fields
from odoo.tests.common import TransactionCase
from odoo.addons.bromelia.controllers import main

#class for creating and testing test cases for bromelia authenticate  
class TestBromeliaAuthentication(TransactionCase):

    def setUp(self):
        super().setUp()

        #creates an instance of our custom authentication controller
        self.controller = main.BromeliaAuthentication()

        #create a fake request so we can test the controller without
        #sending actual HTTP requests
        self.request_mock = MagicMock()

        #replace the real request with our fake request
        self.request_patch = patch.object(
            main, 'request', self.request_mock
        )
        self.request_patch.start()
        self.addCleanup(self.request_patch.stop)

        #create a fake logged in user
        self.user_mock = MagicMock()
        self.user_mock.login = 'test@example.com'
        self.user_mock.phone = '0501234567'

        #make request.env.user.sudo() return our fake user.
        self.request_mock.env.user.sudo.return_value = self.user_mock

    #method used to call the original controller method without Odoo's HTTP route wrapper
    def call_controller(self, method_name, **kwargs):
        method = getattr(self.controller, method_name)
        return method.__wrapped__(self.controller, **kwargs)

    #method to test whether the authentication page displays the correct information
    def test_authenticate_page(self):

        #set the fake render method to return a simulated OTP page response
        self.request_mock.render.return_value = 'OTP page'

        #call the authentication page controller method
        result = self.call_controller('authenticate_page')

        #check that the correct authentication page template is called exactly once
        #with the expected error, message, channel, and masked contact details
        self.request_mock.render.assert_called_once_with(
            'bromelia.authenticate_template',
            {
                'error': None,
                'message': None,
                'channel': 'email',
                'masked_email': 'te***@example.com',
                'masked_phone': '***-***-4567',
            }
        )

        #check that the controller returns the authentication page response
        self.assertEqual(result, 'OTP page')

    #method to test whether an OTP is generated using the selected SMS channel
    def test_authenticate_send_channel(self):

        with patch.object(main, '_generate_and_save_otp') as otp_mock:

            #call the controller method using SMS as the verification channel
            self.call_controller(
                'authenticate_send_channel',
                channel='sms'
            )

            #check that the OTP generation function is called exactly once
            #with the correct user and SMS channel
            otp_mock.assert_called_once_with(
                self.user_mock,
                channel='sms'
            )

            #check that the controller returns an OK response
            #with the correct content type.
            self.request_mock.make_response.assert_called_once_with(
                'OK',
                headers=[('Content-Type', 'text/plain')]
            )

    #method to test whether an invalid channel defaults to email
    def test_authenticate_send_invalid_channel(self):

        with patch.object(main, '_generate_and_save_otp') as otp_mock:

            self.call_controller(
                'authenticate_send_channel',
                channel='whatsapp'
            )

            otp_mock.assert_called_once_with(
                self.user_mock,
                channel='email'
            )

    #method to test whether the resend function generates a new OTP
    def test_authenticate_resend(self):
        #set the fake redirect method to return a simulated response
        self.request_mock.redirect.return_value = 'Redirect response'

        with patch.object(main, '_generate_and_save_otp') as otp_mock:
            #call the resend method using email as the verification channel
            result = self.call_controller(
                'authenticate_resend',
                channel='email'
            )

            #check that a new OTP is requested exactly once
            #for the correct user using the email channel
            otp_mock.assert_called_once_with(
                self.user_mock,
                channel='email'
            )

            #check that the controller redirects the user after requesting a new OTP
            self.request_mock.redirect.assert_called_once()
            # Check that the controller returns the redirect response
            self.assertEqual(result, 'Redirect response')

    #method to test whether an invalid resend channel defaults to email
    def test_authenticate_resend_invalid_channel(self):

        self.request_mock.redirect.return_value = 'Redirect response'

        with patch.object(main, '_generate_and_save_otp') as otp_mock:

            result = self.call_controller(
                'authenticate_resend',
                channel='whatsapp'
            )

            otp_mock.assert_called_once_with(
                self.user_mock,
                channel='email'
            )

            self.request_mock.redirect.assert_called_once()
            self.assertEqual(result, 'Redirect response')

    #method to test whether an incorrect OTP is rejected
    def test_authenticate_verify_invalid_code(self):

        self.user_mock.auth_code = '123456'
        self.user_mock.auth_code_expiry = (
            fields.Datetime.now() + timedelta(minutes=5)
        )

        self.request_mock.redirect.return_value = 'Redirect response'

        result = self.call_controller(
            'authenticate_verify',
            code='654321',
            channel='email'
        )

        #check that the user's account information is not updated
        #because the submitted OTP does not match the stored OTP
        self.user_mock.write.assert_not_called()
        #check that the controller redirects the user after rejecting the OTP
        self.request_mock.redirect.assert_called_once()
        #check that the controller returns the redirect response
        self.assertEqual(result, 'Redirect response')

    #method to test whether an expired OTP is rejected.
    def test_authenticate_verify_expired_code(self):

        self.user_mock.auth_code = '123456'
        self.user_mock.auth_code_expiry = (
            fields.Datetime.now() - timedelta(minutes=5)
        )

        self.request_mock.redirect.return_value = 'Redirect response'

        result = self.call_controller(
            'authenticate_verify',
            code='123456',
            channel='email'
        )

        self.user_mock.write.assert_not_called()
        self.request_mock.redirect.assert_called_once()
        self.assertEqual(result, 'Redirect response')

    #method to test whether a correct OTP verifies the user
    def test_authenticate_verify_valid_code(self):

        self.user_mock.auth_code = '123456'
        self.user_mock.auth_code_expiry = (
            fields.Datetime.now() + timedelta(minutes=5)
        )

        self.request_mock.redirect.return_value = 'Redirect response'

        result = self.call_controller(
            'authenticate_verify',
            code='123456',
            channel='email'
        )

        self.user_mock.write.assert_called_once_with({
            'is_bromelia_verified': True,
            'auth_code': False,
            'auth_code_expiry': False,
        })

        self.request_mock.redirect.assert_called_once_with(
            '/bromelia/home'
        )

        self.assertEqual(result, 'Redirect response')

    #method to test whether an empty OTP is rejected
    def test_authenticate_verify_missing_code(self):

        self.user_mock.auth_code = '123456'
        self.user_mock.auth_code_expiry = (
            fields.Datetime.now() + timedelta(minutes=5)
        )

        self.request_mock.redirect.return_value = 'Redirect response'

        result = self.call_controller(
            'authenticate_verify',
            code='',
            channel='email'
        )

        self.user_mock.write.assert_not_called()
        self.request_mock.redirect.assert_called_once()
        self.assertEqual(result, 'Redirect response')

    #method to test whether an email OTP is generated and saved correctly
    def test_generate_email_otp(self):

        #make the fake user's sudo() method return the same fake user
        self.user_mock.sudo.return_value = self.user_mock

        #replace the random number generator with a fixed OTP for testing
        with patch.object(main.random, 'randint', return_value=123456):

            #generate an OTP using the email channel
            code = main._generate_and_save_otp(
                self.user_mock,
                channel='email'
            )

            #check that the generated OTP is correct
            self.assertEqual(code, '123456')

            #get the information that was saved to the user's account
            saved_values = self.user_mock.write.call_args[0][0]

            #check that the correct OTP was saved
            self.assertEqual(saved_values['auth_code'], '123456')

            #check that an expiry time was saved for the OTP
            self.assertTrue(saved_values['auth_code_expiry'])

            #make sure the user is not marked as verified yet
            self.assertFalse(saved_values['is_bromelia_verified'])

            #check that the user's record is refreshed after saving the OTP
            self.user_mock.invalidate_recordset.assert_called_once_with([
                'auth_code',
                'auth_code_expiry',
                'is_bromelia_verified',
            ])

        #configuration used to run tests:
        # & "C:\Program Files\Odoo 19.0.20260714\python\python.exe" "C:\Program Files\Odoo 19.0.20260714\server\odoo-bin" -c "C:\Program Files\Odoo 19.0.20260714\server\odoo.conf" -d admin -u bromelia --test-enable --test-tags="/bromelia:TestBromeliaAuthentication" --stop-after-init
