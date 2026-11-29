#MagicMock creates fake objects so we can test without using real requests or database operations
#Patch temporarily replaces real objects or methods with fake ones during testing
#transactionCase is a odoo provided class used to create test cases with database transaction handling
#import custom main.py controller file, containing BromeliaSignup

from unittest.mock import MagicMock, patch
from odoo.tests.common import TransactionCase
from odoo.addons.bromelia.controllers import main

#class for creating and testing test cases for bromelia login 
class TestBromeliaLogin(TransactionCase):

    def setUp(self):
        super().setUp()

        #create an instance of our custom login controller
        self.controller = main.BromeliaLogin()

        #create a fake request object
        self.request_mock = MagicMock()

         #replace odoo real request with fake request
        self.request_patch = patch.object(main, 'request', self.request_mock)
        self.request_patch.start()

        #restore the original request after the test finishes
        self.addCleanup(self.request_patch.stop)

        #set the database name and simulate a redirect response
        self.request_mock.db = 'admin'
        self.request_mock.redirect.return_value = 'Redirect response'

        #create a fake user with a login email.
        self.user_mock = MagicMock()
        self.user_mock.login = 'test@example.com'

        #simulate searching for a user in the database
        self.request_mock.env['res.users'].sudo().search.return_value = self.user_mock

    #method to test for missing credentials 
    def test_login_missing_credentials(self):

        #call the login method with empty credentials
        result = self.controller.login_submit(
            login='',
            password='',
            role='guest'
        )

        #check that the controller redirects the user
        self.request_mock.redirect.assert_called_once()

        #get the URL passed to the redirect method
        redirect_url = self.request_mock.redirect.call_args[0][0]

        #check that the redirect URL contains the login error parameter
        self.assertIn('/bromelia/login?error=', redirect_url)

        #check that the error message does not contain "Wrong"
        #verifies that the missing credentials case doesn't display an error intended for incorrect credentials
        self.assertNotIn('Wrong', redirect_url)

    #method to test invalid credentials 
    def test_login_invalid_credentials(self):

        #simulate an authentication failure
        self.request_mock.session.authenticate.side_effect = Exception(
            'Invalid credentials'
        )

        #attempt login using incorrect credentials
        result = self.controller.login_submit(
            login='wrong@example.com',
            password='WrongPassword123',
            role='guest'
        )

        #check that the authentication method was called
        self.request_mock.session.authenticate.assert_called_once()

        #check that the user is redirected after the failed login
        self.request_mock.redirect.assert_called_once()

        #Check that the controller returns a successful HTTP response
        self.assertEqual(result.status_code, 200)

    #method to test for valid login details
    def test_login_valid_credentials(self):

        #simulate successful authentication
        self.request_mock.session.authenticate.return_value = {
            'uid': 2,
            'auth_method': 'password',
            'mfa': 'default'
        }

        #attempt login using valid credentials
        result = self.controller.login_submit(
            login='test@example.com',
            password='TestPassword123',
            role='guest'
        )

        #check that authentication was called with the correct details
        self.request_mock.session.authenticate.assert_called_once_with(
            self.request_mock.env,
            {
                'login': 'test@example.com',
                'password': 'TestPassword123',
                'type': 'password',
            }
        )

        #check that the controller returns a successful HTTP response
        self.assertEqual(result.status_code, 200)

        #configuration used to run tests:
        # & "C:\Program Files\Odoo 19.0.20260714\python\python.exe" "C:\Program Files\Odoo 19.0.20260714\server\odoo-bin" -c "C:\Program Files\Odoo 19.0.20260714\server\odoo.conf" -d admin -u bromelia --test-enable --test-tags="/bromelia:TestBromeliaLogin" --stop-after-init