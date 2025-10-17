import pandas as pd
import re
import os

def process_leads_data():
    """
    Process the leads CSV data for the calling system
    """
    leads_path = os.path.join("leads", "leads.csv")
    
    if not os.path.exists(leads_path):
        print("❌ leads.csv not found!")
        return None
    
    try:
        # Read the CSV file
        df = pd.read_csv(leads_path)
        print(f"✅ Loaded {len(df)} leads")
        
        # Clean and format the data
        processed_leads = []
        
        for index, row in df.iterrows():
            # Format phone number from scientific notation
            phone = format_phone_number(row.get('Phone', ''))
            
            if phone and phone != 'Invalid':
                lead = {
                    'shop_name': str(row.get('Shop Nam', 'Unknown')).strip(),
                    'address': str(row.get('Address 1', '')).strip(),
                    'city': str(row.get('City', '')).strip(),
                    'state': str(row.get('State/Prov', '')).strip(),
                    'zip_code': str(row.get('Zip/Postco', '')).strip(),
                    'phone': phone,
                    'email': str(row.get('Email', '')).strip(),
                    'website': str(row.get('Website', '')).strip(),
                    'cbd': str(row.get('CBD', '')).strip(),
                    'kratom': str(row.get('Kratom', '')).strip(),
                    'biz_type': str(row.get('Biz Type', '')).strip(),
                    'mj': str(row.get('MJ', '')).strip()
                }
                processed_leads.append(lead)
        
        print(f"✅ Processed {len(processed_leads)} valid leads with phone numbers")
        return processed_leads
        
    except Exception as e:
        print(f"❌ Error processing leads: {e}")
        return None

def format_phone_number(phone_input):
    """
    Convert scientific notation phone numbers to standard format
    """
    try:
        if pd.isna(phone_input) or phone_input == '':
            return 'Invalid'
        
        # Convert to string and handle scientific notation
        phone_str = str(phone_input)
        
        # If it's in scientific notation (e.g., 3.35E+09)
        if 'E+' in phone_str or 'e+' in phone_str:
            phone_num = float(phone_str)
            phone_str = str(int(phone_num))
        
        # Remove any non-digit characters
        digits_only = re.sub(r'\D', '', phone_str)
        
        # Format as US phone number
        if len(digits_only) == 10:
            return f"+1{digits_only}"
        elif len(digits_only) == 11 and digits_only.startswith('1'):
            return f"+{digits_only}"
        else:
            return 'Invalid'
            
    except Exception as e:
        print(f"Error formatting phone {phone_input}: {e}")
        return 'Invalid'

def get_leads_by_city(city_name=None):
    """
    Get leads filtered by city
    """
    leads = process_leads_data()
    if not leads:
        return []
    
    if city_name:
        filtered_leads = [lead for lead in leads if city_name.lower() in lead['city'].lower()]
        print(f"✅ Found {len(filtered_leads)} leads in {city_name}")
        return filtered_leads
    
    return leads

def get_leads_by_business_type(biz_type=None):
    """
    Get leads filtered by business type
    """
    leads = process_leads_data()
    if not leads:
        return []
    
    if biz_type:
        filtered_leads = [lead for lead in leads if lead['biz_type'] == biz_type]
        print(f"✅ Found {len(filtered_leads)} leads with business type {biz_type}")
        return filtered_leads
    
    return leads

def get_cbd_kratom_leads():
    """
    Get leads that sell CBD or Kratom (likely to be interested in detox products)
    """
    leads = process_leads_data()
    if not leads:
        return []
    
    filtered_leads = []
    for lead in leads:
        if lead['cbd'].lower() == 'yes' or lead['kratom'].lower() == 'yes':
            filtered_leads.append(lead)
    
    print(f"✅ Found {len(filtered_leads)} leads selling CBD or Kratom")
    return filtered_leads

def display_sample_leads(leads, count=5):
    """
    Display sample leads for review
    """
    print(f"\n📋 Sample Leads ({count} of {len(leads)}):")
    print("-" * 80)
    
    for i, lead in enumerate(leads[:count]):
        print(f"{i+1}. {lead['shop_name']}")
        print(f"   📍 {lead['address']}, {lead['city']}, {lead['state']} {lead['zip_code']}")
        print(f"   📞 {lead['phone']}")
        print(f"   🏪 Type: {lead['biz_type']} | CBD: {lead['cbd']} | Kratom: {lead['kratom']}")
        print()

if __name__ == "__main__":
    print("🔍 Processing Leads Data...")
    print("=" * 50)
    
    # Process all leads
    all_leads = process_leads_data()
    if all_leads:
        display_sample_leads(all_leads)
        
        # Show statistics
        print(f"📊 Statistics:")
        print(f"   Total leads: {len(all_leads)}")
        
        # Count by business type
        biz_types = {}
        for lead in all_leads:
            biz_type = lead['biz_type']
            biz_types[biz_type] = biz_types.get(biz_type, 0) + 1
        
        print(f"   Business types: {biz_types}")
        
        # Count CBD/Kratom shops
        cbd_kratom_leads = get_cbd_kratom_leads()
        print(f"   CBD/Kratom shops: {len(cbd_kratom_leads)}")
        
        # Count by city
        cities = {}
        for lead in all_leads:
            city = lead['city']
            cities[city] = cities.get(city, 0) + 1
        
        print(f"   Top cities: {dict(sorted(cities.items(), key=lambda x: x[1], reverse=True)[:5])}")
