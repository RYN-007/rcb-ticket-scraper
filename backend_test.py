import requests
import sys
import time
from datetime import datetime
import json

class EmailNotificationTester:
    def __init__(self, base_url="https://ticket-drop-watcher.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, response_data=None, error_msg=None):
        """Log test results"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
        
        result = {
            "test_name": name,
            "success": success,
            "timestamp": datetime.now().isoformat(),
            "response_data": response_data,
            "error": error_msg
        }
        self.test_results.append(result)
        
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{status} - {name}")
        if error_msg:
            print(f"    Error: {error_msg}")
        if response_data and isinstance(response_data, dict):
            print(f"    Response: {json.dumps(response_data, indent=2)[:200]}...")
        print()

    def test_api_health(self):
        """Test if API is accessible"""
        try:
            response = requests.get(f"{self.api_url}/", timeout=10)
            success = response.status_code == 200
            data = response.json() if success else None
            self.log_test("API Health Check", success, data, 
                         None if success else f"HTTP {response.status_code}")
            return success
        except Exception as e:
            self.log_test("API Health Check", False, None, str(e))
            return False

    def test_email_status_configuration(self):
        """Test email configuration in scraper status"""
        try:
            response = requests.get(f"{self.api_url}/scraper/status", timeout=10)
            success = response.status_code == 200
            
            if success:
                data = response.json()
                
                # Check email_configured field
                email_configured = data.get('email_configured', False)
                if not email_configured:
                    self.log_test("Email Configuration Status", False, 
                                data, "email_configured is False - Resend API not properly configured")
                    return False
                
                # Check email_recipient field
                email_recipient = data.get('email_recipient', '')
                expected_email = 'ai.ryn.mee@gmail.com'
                if email_recipient != expected_email:
                    self.log_test("Email Recipient Configuration", False, 
                                data, f"Expected: {expected_email}, Got: {email_recipient}")
                    return False
                
                self.log_test("Email Configuration Status", True, 
                            {"email_configured": email_configured, "email_recipient": email_recipient})
                return True
            else:
                self.log_test("Email Configuration Status", False, 
                            None, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Email Configuration Status", False, None, str(e))
            return False

    def test_manual_trigger_with_email(self):
        """Test manual trigger works with email integration"""
        try:
            print("🔍 Testing manual trigger with email integration...")
            response = requests.post(f"{self.api_url}/scraper/trigger", timeout=30)
            success = response.status_code == 200
            
            if success:
                data = response.json()
                required_fields = ['message', 'log_id']
                
                for field in required_fields:
                    if field not in data:
                        self.log_test("Manual Trigger Email Integration", False, 
                                    data, f"Missing field: {field}")
                        return False
                
                self.log_test("Manual Trigger Email Integration", True, data)
                time.sleep(3)  # Wait for processing
                return True
            else:
                self.log_test("Manual Trigger Email Integration", False, 
                            None, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Manual Trigger Email Integration", False, None, str(e))
            return False

    def test_scraping_logs_functionality(self):
        """Test that scraping logs work after email integration"""
        try:
            response = requests.get(f"{self.api_url}/scraper/logs?limit=5", timeout=10)
            success = response.status_code == 200
            
            if success:
                data = response.json()
                logs = data.get('logs', [])
                
                if not logs:
                    self.log_test("Scraping Logs After Email Integration", False, 
                                data, "No logs found")
                    return False
                
                latest_log = logs[0]
                required_fields = ['timestamp', 'status', 'message', 'tickets_found']
                
                for field in required_fields:
                    if field not in latest_log:
                        self.log_test("Scraping Logs Structure", False, 
                                    latest_log, f"Missing field: {field}")
                        return False
                
                result_data = {
                    "total_logs": len(logs),
                    "latest_log": latest_log
                }
                
                self.log_test("Scraping Logs After Email Integration", True, result_data)
                return True
            else:
                self.log_test("Scraping Logs After Email Integration", False, 
                            None, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Scraping Logs After Email Integration", False, None, str(e))
            return False

    def test_email_notifications_logging(self):
        """Test that email notifications are logged properly"""
        try:
            response = requests.get(f"{self.api_url}/notifications?limit=10", timeout=10)
            success = response.status_code == 200
            
            if success:
                data = response.json()
                notifications = data.get('notifications', [])
                
                # Look for email-related notifications
                email_notifications = [n for n in notifications if 'email' in n.get('message', '').lower()]
                
                result_data = {
                    "total_notifications": len(notifications),
                    "email_notifications": len(email_notifications),
                    "recent_notifications": notifications[:3] if notifications else []
                }
                
                self.log_test("Email Notifications Logging", True, result_data)
                return True
            else:
                self.log_test("Email Notifications Logging", False, 
                            None, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Email Notifications Logging", False, None, str(e))
            return False

    def test_slack_config_endpoint(self):
        """Test Slack config endpoint still works with email integration"""
        try:
            response = requests.get(f"{self.api_url}/config/slack", timeout=10)
            success = response.status_code == 200
            
            if success:
                data = response.json()
                self.log_test("Slack Config Endpoint Compatibility", True, data)
                return True
            else:
                self.log_test("Slack Config Endpoint Compatibility", False, 
                            None, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Slack Config Endpoint Compatibility", False, None, str(e))
            return False

    def run_all_tests(self):
        """Run all email notification tests"""
        print("🚀 Starting Email Notification Integration Tests")
        print("=" * 70)
        
        tests = [
            ("API Health", self.test_api_health),
            ("Email Config in Status", self.test_email_status_configuration),
            ("Manual Trigger with Email", self.test_manual_trigger_with_email),
            ("Scraping Logs Functionality", self.test_scraping_logs_functionality),
            ("Email Notifications Logging", self.test_email_notifications_logging),
            ("Slack Compatibility", self.test_slack_config_endpoint),
        ]
        
        for test_name, test_func in tests:
            print(f"🔍 Running: {test_name}")
            test_func()
        
        print("=" * 70)
        print(f"📊 FINAL RESULTS: {self.tests_passed}/{self.tests_run} tests passed")
        
        success_rate = (self.tests_passed / self.tests_run) * 100 if self.tests_run > 0 else 0
        print(f"📈 Success Rate: {success_rate:.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All email notification integration tests PASSED!")
            return 0
        else:
            print("⚠️  Some email notification integration tests FAILED!")
            failed_tests = [r for r in self.test_results if not r['success']]
            print(f"❌ Failed tests: {[t['test_name'] for t in failed_tests]}")
            return 1

def main():
    tester = EmailNotificationTester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())