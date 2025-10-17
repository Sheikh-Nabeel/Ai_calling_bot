import requests
import time
import json
from leads_processor import process_leads_data, get_cbd_kratom_leads, get_leads_by_city

def bulk_call_leads(leads=None, delay_between_calls=30, max_calls=10):
    """
    Make bulk calls to leads
    """
    if not leads:
        print("🔍 Getting CBD/Kratom leads (most likely to buy detox products)...")
        leads = get_cbd_kratom_leads()
    
    if not leads:
        print("❌ No leads found!")
        return
    
    print(f"📞 Starting bulk calling to {min(len(leads), max_calls)} leads")
    print(f"⏱️  Delay between calls: {delay_between_calls} seconds")
    print("=" * 50)
    
    successful_calls = 0
    failed_calls = 0
    
    for i, lead in enumerate(leads[:max_calls]):
        print(f"\n📞 Call {i+1}/{min(len(leads), max_calls)}")
        print(f"🏪 Shop: {lead['shop_name']}")
        print(f"📍 Location: {lead['city']}, {lead['state']}")
        print(f"📞 Phone: {lead['phone']}")
        
        try:
            # Make the call
            response = requests.post(f"http://localhost:5000/call/{lead['phone']}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Call initiated: {data.get('call_sid', 'Unknown')}")
                successful_calls += 1
            else:
                print(f"❌ Call failed: {response.status_code} - {response.text}")
                failed_calls += 1
                
        except requests.exceptions.ConnectionError:
            print("❌ Connection Error: Make sure the server is running!")
            print("   Run: python app.py")
            break
        except Exception as e:
            print(f"❌ Error: {e}")
            failed_calls += 1
        
        # Delay between calls (except for the last one)
        if i < min(len(leads), max_calls) - 1:
            print(f"⏱️  Waiting {delay_between_calls} seconds before next call...")
            time.sleep(delay_between_calls)
    
    print("\n" + "=" * 50)
    print(f"📊 Bulk Calling Complete!")
    print(f"   ✅ Successful calls: {successful_calls}")
    print(f"   ❌ Failed calls: {failed_calls}")
    print(f"   📈 Success rate: {(successful_calls/(successful_calls+failed_calls)*100):.1f}%" if (successful_calls+failed_calls) > 0 else "N/A")

def call_specific_city(city_name, max_calls=5):
    """
    Call leads in a specific city
    """
    print(f"🏙️  Getting leads for {city_name}...")
    leads = get_leads_by_city(city_name)
    
    if not leads:
        print(f"❌ No leads found in {city_name}")
        return
    
    print(f"📞 Found {len(leads)} leads in {city_name}")
    bulk_call_leads(leads, delay_between_calls=60, max_calls=max_calls)

def call_top_leads(max_calls=5):
    """
    Call the most promising leads (CBD/Kratom shops)
    """
    print("🎯 Calling top prospects (CBD/Kratom shops)...")
    leads = get_cbd_kratom_leads()
    
    if not leads:
        print("❌ No CBD/Kratom leads found")
        return
    
    bulk_call_leads(leads, delay_between_calls=45, max_calls=max_calls)

def test_single_call():
    """
    Test with a single call first
    """
    print("🧪 Testing with a single call...")
    leads = get_cbd_kratom_leads()
    
    if not leads:
        print("❌ No leads found for testing")
        return
    
    # Use the first lead for testing
    test_lead = leads[0]
    print(f"📞 Test call to: {test_lead['shop_name']} ({test_lead['phone']})")
    
    try:
        response = requests.post(f"http://localhost:5000/call/{test_lead['phone']}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Test call successful: {data}")
        else:
            print(f"❌ Test call failed: {response.status_code} - {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection Error: Make sure the server is running!")
        print("   Run: python app.py")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    print("🤖 TicTox AI Bulk Calling System")
    print("=" * 50)
    
    # Check if server is running
    try:
        response = requests.get("http://localhost:5000/testchat")
        if response.status_code == 200:
            print("✅ Server is running")
        else:
            print("❌ Server not responding properly")
    except:
        print("❌ Server not running! Please start with: python app.py")
        exit()
    
    print("\nChoose an option:")
    print("1. Test single call")
    print("2. Call top prospects (CBD/Kratom shops)")
    print("3. Call specific city")
    print("4. Custom bulk calling")
    
    choice = input("\nEnter choice (1-4): ").strip()
    
    if choice == "1":
        test_single_call()
    elif choice == "2":
        max_calls = int(input("Max calls (default 5): ") or "5")
        call_top_leads(max_calls)
    elif choice == "3":
        city = input("Enter city name: ").strip()
        max_calls = int(input("Max calls (default 5): ") or "5")
        call_specific_city(city, max_calls)
    elif choice == "4":
        max_calls = int(input("Max calls (default 10): ") or "10")
        delay = int(input("Delay between calls in seconds (default 30): ") or "30")
        bulk_call_leads(max_calls=max_calls, delay_between_calls=delay)
    else:
        print("Invalid choice!")
