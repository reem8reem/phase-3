#MagicMock creates fake objects so we can test without using real requests or database operations
#Patch temporarily replaces real objects or methods with fake ones during testing
#transactionCase is a odoo provided class used to create test cases with database transaction handling
#UserError is an odoo exception raised when something is invalid, such as a missing phone number
#AuthSignupHome is odoo's original signup controller, which Bromelia inherits from
#import custom main.py controller file, containing BromeliaSignup

from odoo.exceptions import UserError
from unittest.mock import MagicMock, patch
from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.bromelia.controllers import main

#print added to check whether the test file was being loaded
print("BROMELIA SIGNUP TEST FILE LOADED", flush=True)

#replaces the translation function _() inside our controller file 
#with a simple function that returns the original message
main._ = lambda message: message

#class for creating and testing test cases for bromelia sign up
class TestBromeliaSignup(TransactionCase):

    def setUp(self):
        super().setUp()

        #creates an instance of BromeliaSignup controller
        self.controller = main.BromeliaSignup()

        #creates a fake request object
        self.request_mock = MagicMock()
        #temporarily replaces the request object 
        self.request_patch = patch.object(main, 'request', self.request_mock)
        self.request_patch.start()
        #registers a cleanup operation that restores the original request
        self.addCleanup(self.request_patch.stop)

        #Creating and returning fake database objects (fake evm and users model)
        self.request_mock.env = MagicMock()

        self.users_mock = MagicMock() 
        self.sudo_mock = MagicMock()

        self.request_mock.env.__getitem__.return_value = self.users_mock
        self.users_mock.sudo.return_value = self.sudo_mock
        self.sudo_mock.search.return_value = False

        self.parent_patch = patch.object(
            AuthSignupHome,
            '_prepare_signup_values',
            return_value={
                'name': 'Test User',
                'login': 'test_signup@example.com'
            }
        )
        self.parent_patch.start()
        self.addCleanup(self.parent_patch.stop)

    #method to provide fake signup details for testing
    def get_signup_values(self, role='guest', phone='0501234567'):
        self.request_mock.params = {
            'bromelia_role': role,
            'phone': phone,
        }

        return self.controller._prepare_signup_values({
            'name': 'Test User',
            'login': 'test_signup@example.com',
            'password': 'TestPassword123',
            'confirm_password': 'TestPassword123',
        })

    #method to test valid signup details 
    def test_signup_valid_details(self):
        
        #get fake sign up details 
        values = self.get_signup_values()

        #check users details 
        self.assertEqual(values['bromelia_role'], 'guest')
        self.assertEqual(values['phone'], '0501234567')

        #display test results in the terminal
        print("User role is correct (PASS)", flush=True)
        print("Phone number is correct (PASS)", flush=True)

    #method to test for missing phone values
    def test_signup_missing_phone(self):

        with self.assertRaises(UserError):
            self.get_signup_values(phone='')

        print("Missing phone number was rejected (PASS)", flush=True)

    #method to test for duplicate phone values
    def test_signup_duplicate_phone(self):

        #changes value of mocked search to true which makes it seem like we have duplicate values
        self.sudo_mock.search.return_value = True

        #calls the fake details to test them 
        with self.assertRaises(UserError):
            self.get_signup_values()

        print("Duplicate phone number was rejected (PASS)", flush=True)

    #method to test invalid roles
    def test_signup_invalid_role(self):

        values = self.get_signup_values(role='admin')

        self.assertEqual(values['bromelia_role'], 'guest')

        print("Invalid role was changed to guest (PASS)", flush=True)

    #configuration used to run tests:
    # & "C:\Program Files\Odoo 19.0.20260714\python\python.exe" "C:\Program Files\Odoo 19.0.20260714\server\odoo-bin" -c "C:\Program Files\Odoo 19.0.20260714\server\odoo.conf" -d admin -u bromelia --test-enable --test-tags="/bromelia:TestBromeliaSignup" --stop-after-init