#!/usr/bin/env python3
"""
Simple test script for admin functionality
"""
import requests
import json

BASE_URL = "http://127.0.0.1:8000"

def test_admin_setup():
    """Test admin account setup"""
    print("Testing admin account setup...")
    
    url = f"{BASE_URL}/auth/admin/setup"
    data = {"email": "admin@greenhouse.com"}
    
    try:
        response = requests.post(url, json=data)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Admin account created successfully!")
            print(f"Email: {result.get('email')}")
            print(f"Private Key: {result.get('private_key')}")
            return result
        else:
            print(f"❌ Failed to create admin account: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Error during admin setup: {e}")
        return None

def test_admin_login(email, private_key):
    """Test admin login"""
    print("\nTesting admin login...")
    
    url = f"{BASE_URL}/auth/admin/login"
    data = {
        "email": email,
        "private_key": private_key
    }
    
    try:
        response = requests.post(url, json=data)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Admin login successful!")
            print(f"Access Token: {result.get('access_token')[:50]}...")
            return result.get('access_token')
        else:
            print(f"❌ Admin login failed: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Error during admin login: {e}")
        return None

def test_endpoints():
    """Test available endpoints"""
    print("\nTesting available endpoints...")
    
    try:
        response = requests.get(f"{BASE_URL}/docs")
        if response.status_code == 200:
            print("✅ API documentation is accessible")
        else:
            print(f"❌ API documentation not accessible: {response.status_code}")
            
        # Test a simple endpoint
        response = requests.get(f"{BASE_URL}/")
        print(f"Root endpoint status: {response.status_code}")
        
    except Exception as e:
        print(f"❌ Error testing endpoints: {e}")

if __name__ == "__main__":
    print("🚀 Starting admin functionality tests...\n")
    
    # Test endpoints first
    test_endpoints()
    
    # Test admin setup
    admin_result = test_admin_setup()
    
    if admin_result:
        # Test admin login
        email = admin_result.get('email')
        private_key = admin_result.get('private_key')
        
        if email and private_key:
            token = test_admin_login(email, private_key)
            if token:
                print(f"\n✅ All admin tests passed!")
            else:
                print(f"\n❌ Admin login test failed")
        else:
            print("❌ Missing email or private key from setup response")
    else:
        print(f"\n❌ Admin setup test failed")
    
    print("\n🏁 Tests completed!")