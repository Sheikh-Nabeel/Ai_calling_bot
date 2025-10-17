import requests
import json

# Test the conversation API
def test_conversation():
    base_url = "http://localhost:5000"
    
    # Test 1: Initial conversation (AI starts)
    print("=== Test 1: AI Opening ===")
    response = requests.post(f"{base_url}/test-conversation", 
                           json={"conversation": []})
    print("AI:", response.json()["ai"])
    
    # Test 2: Customer says "Yes, I'm the owner"
    print("\n=== Test 2: Customer is Owner ===")
    conversation = [
        {"role": "ai", "text": "Hello, I'm looking for the store owner or buyer, is that you?"},
        {"role": "shopkeeper", "text": "Yes, I'm the owner. What's this about?"}
    ]
    response = requests.post(f"{base_url}/test-conversation", 
                           json={"conversation": conversation})
    print("AI:", response.json()["ai"])
    
    # Test 3: Customer says "No, I don't want it"
    print("\n=== Test 3: Customer Says No ===")
    conversation = [
        {"role": "ai", "text": "Hello, I'm looking for the store owner or buyer, is that you?"},
        {"role": "shopkeeper", "text": "Yes, I'm the owner."},
        {"role": "ai", "text": "My name is Sarah, don't worry it's not a normal sales call (laugh), my company tictox invented a new GUMMY DETOX..."},
        {"role": "shopkeeper", "text": "No, I don't want it. We're happy with what we have."}
    ]
    response = requests.post(f"{base_url}/test-conversation", 
                           json={"conversation": conversation})
    print("AI:", response.json()["ai"])
    
    # Test 4: Customer shows interest
    print("\n=== Test 4: Customer Shows Interest ===")
    conversation = [
        {"role": "ai", "text": "Hello, I'm looking for the store owner or buyer, is that you?"},
        {"role": "shopkeeper", "text": "Yes, I'm the buyer."},
        {"role": "ai", "text": "My name is Sarah, don't worry it's not a normal sales call (laugh), my company tictox invented a new GUMMY DETOX..."},
        {"role": "shopkeeper", "text": "That sounds interesting. Tell me more."}
    ]
    response = requests.post(f"{base_url}/test-conversation", 
                           json={"conversation": conversation})
    print("AI:", response.json()["ai"])

if __name__ == "__main__":
    test_conversation()
