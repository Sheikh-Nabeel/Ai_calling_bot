# AI Call Starter Python Project - Complete Index

## Project Overview
This is a comprehensive AI-powered telemarketing system designed to sell TicTox detox gummies to smoke shops. The system integrates multiple technologies including Twilio for phone calls, OpenAI for AI conversations and text-to-speech, Shopify for order management, and Flask for the web API.

## Project Structure

```
AI_Call_Starter_Python_M1/
├── app.py                    # Main Flask application (455 lines)
├── requirements.txt          # Python dependencies
├── README.md                 # Project documentation
├── call_logs.csv            # Call activity logs
├── leads/                   # Lead management
│   └── leads.csv           # Customer leads data
├── scripts/                 # Sales scripts
│   ├── script_option_2.txt # Basic sales script
│   └── script_option_3.txt # Advanced script with rebuttals
├── audio/                   # Generated audio files (empty)
└── venv/                    # Python virtual environment
```

## Core Technologies & Dependencies

### Python Packages (requirements.txt)
- **flask** - Web framework for API endpoints
- **requests** - HTTP client for external API calls
- **python-dotenv** - Environment variable management
- **pandas** - Data manipulation for CSV files
- **twilio** - Phone call and SMS services
- **openai** - AI text generation and speech synthesis
- **pydub** - Audio file processing and conversion

### External Services
- **OpenAI API** - GPT-4o-mini for conversations, TTS for voice generation, Whisper for transcription
- **Twilio** - Phone call infrastructure and webhooks
- **Shopify** - E-commerce platform for order management

## Main Application (app.py)

### Configuration & Setup
- Environment variables loaded from `.env` file
- OpenAI client initialization
- Shopify API configuration (store URL, access token, API version)
- Twilio credentials (SID, auth token, phone number)
- Directory structure setup (audio, scripts, leads)

### Core Functions

#### Audio Processing
- `text_hash_filename()` - Generates unique filenames based on text content
- `generate_tts_openai_and_convert()` - Converts text to speech using OpenAI TTS
- `download_recording_to_file()` - Downloads Twilio call recordings
- `convert_to_wav_16k_mono()` - Converts audio to telephony-compatible format
- `transcribe_audio_with_openai()` - Transcribes audio using OpenAI Whisper

#### AI Conversation
- `llm_generate_reply()` - Generates AI responses using GPT-4o-mini with sales script context

### API Endpoints

#### Shopify Integration
- `GET /test-shopify` - Tests Shopify API connectivity
- `POST /create-order` - Creates orders in Shopify system

#### Lead Management
- `GET /leads` - Retrieves leads from CSV file

#### Audio Generation
- `GET /audio/<filename>` - Serves generated audio files
- `POST /generate-audio` - Generates TTS audio from script text or file

#### Phone Call System
- `POST/GET /call/<phone>` - Initiates outbound calls with TTS audio
- `POST/GET /twilio/voice` - Twilio webhook for call initiation
- `POST /twilio/recording` - Processes call recordings and generates AI responses

#### Testing & Development
- `POST /test-conversation` - Tests AI conversation flow
- `GET /testchat` - Web-based chat interface for testing

## Sales Scripts

### Script Option 2 (Basic)
- Simple opening: "Hello, I'm looking for the store owner or buyer is that you?"
- Main pitch: Gummy detox product introduction
- Basic rebuttal handling
- Order closing: Half case (6 units) + 6 free for $60, profit $240

### Script Option 3 (Advanced)
- Comprehensive rebuttal system (18 different scenarios)
- Advanced closing techniques
- Credit card handling procedures
- Multi-store ordering support
- Detailed objection handling

## Data Files

### Leads (leads/leads.csv)
- Customer contact information
- Store details for targeting
- Large dataset (960,417 tokens) - likely extensive lead database

### Call Logs (call_logs.csv)
- Call initiation timestamps
- Phone numbers called
- Audio files used
- Conversation transcripts
- AI responses generated

## Call Flow Architecture

### Outbound Call Process
1. **Initiation**: `/call/<phone>` endpoint triggers Twilio call
2. **TTS Generation**: Script text converted to audio using OpenAI
3. **Call Execution**: Twilio plays generated audio and records response
4. **Processing**: Recording transcribed, AI generates response
5. **Continuation**: Response converted to speech and played back
6. **Loop**: Process repeats until call ends or order completed

### Interactive Features
- Real-time conversation with AI sales agent
- Dynamic rebuttal selection based on customer responses
- Order processing integration with Shopify
- Call logging and analytics

## Environment Configuration

### Required Environment Variables
- `OPENAI_API_KEY` - OpenAI API access
- `SHOPIFY_STORE_URL` - Shopify store endpoint
- `SHOPIFY_ACCESS_TOKEN` - Shopify API authentication
- `SHOPIFY_API_VERSION` - API version (default: 2024-10)
- `TWILIO_ACCOUNT_SID` - Twilio account identifier
- `TWILIO_AUTH_TOKEN` - Twilio authentication
- `TWILIO_PHONE_NUMBER` - Outbound calling number
- `PUBLIC_BASE_URL` - Public URL for webhooks (ngrok for local testing)

## Key Features

### AI-Powered Sales
- Natural conversation flow using GPT-4o-mini
- Context-aware responses based on sales scripts
- Dynamic rebuttal selection
- Persistent but polite sales approach

### Audio Processing
- High-quality TTS using OpenAI's latest models
- Audio format optimization for telephony
- Caching system for generated audio files
- Real-time audio conversion and processing

### Order Management
- Direct Shopify integration
- Automated order creation
- Customer information capture
- Payment processing preparation

### Call Analytics
- Comprehensive call logging
- Conversation transcript storage
- Performance tracking
- Lead conversion monitoring

## Development & Testing

### Local Development
- Flask development server (port 5000)
- ngrok integration for webhook testing
- Virtual environment setup
- Environment variable configuration

### Testing Tools
- Web-based chat interface (`/testchat`)
- Conversation testing endpoint (`/test-conversation`)
- Shopify API testing (`/test-shopify`)
- Audio generation testing (`/generate-audio`)

## Business Logic

### Product Offering
- **Product**: TicTox Detox Gummies
- **Target Market**: Smoke shops and similar retailers
- **Pricing**: $10 per unit, special offer 6+6 free for $60
- **Profit Margin**: $240 profit on $60 investment
- **Value Proposition**: Easier than liquid detox, better customer experience

### Sales Strategy
- Identify decision makers (store owners/buyers)
- Present gummy format advantage
- Offer small trial orders
- Use multiple rebuttals (up to 5 attempts)
- Focus on profit potential
- Build urgency and scarcity

## Technical Architecture

### Scalability Considerations
- Audio file caching system
- Stateless API design
- External service dependencies
- Webhook-based call processing

### Security Features
- Environment variable protection
- API key management
- Secure webhook handling
- Call recording privacy

### Error Handling
- Graceful failure modes
- Fallback responses
- Technical issue recovery
- Call logging for debugging

## Future Enhancements

### Potential Improvements
- Advanced conversation analytics
- Machine learning for response optimization
- Multi-language support
- Integration with CRM systems
- Advanced reporting dashboard
- A/B testing for scripts

### Scalability Options
- Microservices architecture
- Database integration
- Queue-based call processing
- Load balancing
- Cloud deployment

## Usage Instructions

### Setup
1. Install dependencies: `pip install -r requirements.txt`
2. Configure `.env` file with API credentials
3. Add leads to `leads/leads.csv`
4. Run application: `python app.py`

### Making Calls
1. Use `/call/<phone>` endpoint
2. Monitor via `/testchat` interface
3. Review logs in `call_logs.csv`
4. Process orders through Shopify

This project represents a complete AI-powered telemarketing solution with sophisticated conversation management, audio processing, and e-commerce integration capabilities.
