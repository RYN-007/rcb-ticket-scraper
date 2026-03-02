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
        print(f"\n{status} - {name}")
        if error_msg:
            print(f"   Error: {error_msg}")
        if response_data and success:
            print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")

    def run_test(self, name, method, endpoint, expected_status=200, data=None, timeout=10):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        try:
            print(f"\n🔍 Testing {name}...")
            print(f"   URL: {url}")
            
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=timeout)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=timeout)
            else:
                raise ValueError(f"Unsupported method: {method}")

            success = response.status_code == expected_status
            response_data = None
            
            try:
                response_data = response.json()
            except:
                response_data = {"raw_response": response.text[:500]}
            
            if success:
                self.log_test(name, True, response_data)
            else:
                self.log_test(name, False, response_data, f"Expected {expected_status}, got {response.status_code}")
                
            return success, response_data

        except Exception as e:
            self.log_test(name, False, None, str(e))
            return False, {}

    def test_root_endpoint(self):
        """Test API root endpoint"""
        return self.run_test("API Root", "GET", "")

    def test_scraper_status(self):
        """Test scraper status endpoint"""
        success, data = self.run_test("Scraper Status", "GET", "scraper/status")
        
        if success and data:
            # Validate response structure
            expected_keys = ['is_running', 'last_check', 'next_check', 'tickets_found', 'last_update', 'slack_configured']
            missing_keys = [key for key in expected_keys if key not in data]
            
            if missing_keys:
                self.log_test("Status Response Structure", False, None, f"Missing keys: {missing_keys}")
                return False
            else:
                self.log_test("Status Response Structure", True, {"validated_keys": expected_keys})
        
        return success

    def test_scraper_trigger(self):
        """Test manual scraper trigger"""
        success, data = self.run_test("Manual Scraper Trigger", "POST", "scraper/trigger")
        
        if success and data:
            # Validate response structure
            if 'message' in data and 'log_id' in data:
                self.log_test("Trigger Response Structure", True, {"message": data.get('message'), "log_id": data.get('log_id')})
            else:
                self.log_test("Trigger Response Structure", False, data, "Missing message or log_id")
        
        return success

    def test_scraper_logs(self):
        """Test scraper logs endpoint"""
        success, data = self.run_test("Scraper Logs", "GET", "scraper/logs?limit=10")
        
        if success and data:
            # Validate logs structure
            if 'logs' in data and isinstance(data['logs'], list):
                self.log_test("Logs Response Structure", True, {"log_count": len(data['logs'])})
                
                # Check first log structure if exists
                if data['logs']:
                    first_log = data['logs'][0]
                    required_log_keys = ['timestamp', 'status', 'message', 'tickets_found']
                    missing_log_keys = [key for key in required_log_keys if key not in first_log]
                    
                    if missing_log_keys:
                        self.log_test("Log Entry Structure", False, None, f"Missing log keys: {missing_log_keys}")
                    else:
                        self.log_test("Log Entry Structure", True, {"validated_log_keys": required_log_keys})
            else:
                self.log_test("Logs Response Structure", False, data, "Missing or invalid logs array")
        
        return success

    def test_notifications(self):
        """Test notifications endpoint"""
        success, data = self.run_test("Notifications", "GET", "notifications?limit=10")
        
        if success and data:
            # Validate notifications structure
            if 'notifications' in data and isinstance(data['notifications'], list):
                self.log_test("Notifications Response Structure", True, {"notification_count": len(data['notifications'])})
            else:
                self.log_test("Notifications Response Structure", False, data, "Missing or invalid notifications array")
        
        return success

    def test_slack_config_get(self):
        """Test get Slack configuration"""
        success, data = self.run_test("Get Slack Config", "GET", "config/slack")
        
        if success and data:
            # Validate config structure
            if 'configured' in data:
                self.log_test("Slack Config Structure", True, {"configured": data.get('configured')})
            else:
                self.log_test("Slack Config Structure", False, data, "Missing 'configured' field")
        
        return success

    def test_slack_config_post(self):
        """Test set Slack configuration"""
        test_webhook = "https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXXXXXXXXXX"
        
        success, data = self.run_test(
            "Set Slack Config", 
            "POST", 
            "config/slack",
            data={"webhook_url": test_webhook}
        )
        
        if success and data:
            if 'message' in data:
                self.log_test("Slack Config Set Response", True, {"message": data.get('message')})
            else:
                self.log_test("Slack Config Set Response", False, data, "Missing message field")
        
        return success

    def test_integration_flow(self):
        """Test a complete integration flow"""
        print("\n" + "="*50)
        print("🔄 TESTING INTEGRATION FLOW")
        print("="*50)
        
        # 1. Get initial status
        print("\n1. Getting initial status...")
        success1, status1 = self.run_test("Integration - Initial Status", "GET", "scraper/status")
        
        # 2. Trigger manual scrape
        print("\n2. Triggering manual scrape...")
        success2, trigger_response = self.run_test("Integration - Manual Trigger", "POST", "scraper/trigger")
        
        if success2 and trigger_response:
            log_id = trigger_response.get('log_id')
            print(f"   Generated log ID: {log_id}")
        
        # 3. Wait a moment and check logs
        print("\n3. Waiting 3 seconds and checking logs...")
        time.sleep(3)
        success3, logs = self.run_test("Integration - Check Logs After Trigger", "GET", "scraper/logs?limit=5")
        
        # 4. Check status again
        print("\n4. Checking status after trigger...")
        success4, status2 = self.run_test("Integration - Status After Trigger", "GET", "scraper/status")
        
        # 5. Validate integration
        integration_success = all([success1, success2, success3, success4])
        
        if integration_success:
            # Check if the triggered scrape created a new log
            if logs and 'logs' in logs and logs['logs']:
                recent_log = logs['logs'][0]
                if trigger_response and 'log_id' in trigger_response:
                    if recent_log.get('id') == trigger_response['log_id']:
                        self.log_test("Integration - Log Creation Verification", True, {"log_id_match": True})
                    else:
                        self.log_test("Integration - Log Creation Verification", False, None, "Log ID mismatch")
            
            self.log_test("Complete Integration Flow", True, {"all_steps_passed": True})
        else:
            self.log_test("Complete Integration Flow", False, None, "One or more integration steps failed")
        
        return integration_success

    def run_all_tests(self):
        """Run all API tests"""
        print("🚀 STARTING RCB SCRAPER API TESTS")
        print("="*60)
        print(f"Base URL: {self.base_url}")
        print(f"API URL: {self.api_url}")
        print("="*60)
        
        # Individual endpoint tests
        tests = [
            self.test_root_endpoint,
            self.test_scraper_status,
            self.test_scraper_logs,
            self.test_notifications,
            self.test_slack_config_get,
            self.test_slack_config_post,
            self.test_scraper_trigger,
        ]
        
        for test in tests:
            try:
                test()
            except Exception as e:
                print(f"❌ Test {test.__name__} crashed: {str(e)}")
                self.log_test(test.__name__, False, None, f"Test crashed: {str(e)}")
        
        # Integration flow test
        try:
            self.test_integration_flow()
        except Exception as e:
            print(f"❌ Integration test crashed: {str(e)}")
            self.log_test("Integration Flow", False, None, f"Integration test crashed: {str(e)}")
        
        # Print final results
        self.print_summary()
        
        return self.tests_passed == self.tests_run

    def print_summary(self):
        """Print test summary"""
        print("\n" + "="*60)
        print("📊 TEST SUMMARY")
        print("="*60)
        print(f"Total Tests: {self.tests_run}")
        print(f"Passed: {self.tests_passed}")
        print(f"Failed: {self.tests_run - self.tests_passed}")
        print(f"Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%" if self.tests_run > 0 else "No tests run")
        
        # Show failed tests
        failed_tests = [test for test in self.test_results if not test['success']]
        if failed_tests:
            print("\n❌ FAILED TESTS:")
            for test in failed_tests:
                print(f"   • {test['test_name']}: {test['error']}")
        
        print("\n✅ PASSED TESTS:")
        passed_tests = [test for test in self.test_results if test['success']]
        for test in passed_tests:
            print(f"   • {test['test_name']}")
        
        print("="*60)

def main():
    """Main test runner"""
    tester = RCBScraperAPITester()
    
    try:
        success = tester.run_all_tests()
        return 0 if success else 1
    except KeyboardInterrupt:
        print("\n❌ Tests interrupted by user")
        return 1
    except Exception as e:
        print(f"\n❌ Test suite crashed: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())