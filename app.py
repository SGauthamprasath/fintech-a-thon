from flask import Flask, render_template, request, jsonify,session
from deepgram import DeepgramClient
import os
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
from langchain_nvidia_ai_endpoints import ChatNVIDIA
import json
import logging
from twilio.rest import Client
from flask_sqlalchemy import SQLAlchemy
import requests
import random
import json
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field
from typing import Optional 
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

SERPER_API_KEY = os.getenv("SERPER_API_KEY")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")


# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(BASE_DIR, 'users.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone_no = db.Column(db.String(15), nullable=False, unique=True)

DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
# Scam detection prompt and chain
scam_bait = """You are a cyber crime expert and a scam baiter who is a master in finding whether person is a scammer or not in the field of banking and financial transaction with the deep analysis 
of the {conversation} it self but in very real time therefore very much faster than anybody else and return "true" or "false" and the risk score in percentage only in json format scam result:, risk score:, reason: , return only the json format
if it is not in english , translate it into english and then analyse, don't give anything else apart from  JSON"""
scam_bait_prompt = PromptTemplate(
    input_variables=["conversation"],
    template=scam_bait
)
model = ChatNVIDIA(
  model="meta/llama-3.3-70b-instruct",
  api_key= NVIDIA_API_KEY, 
  temperature=0.2,
  top_p=0.7,
  max_tokens=1024,
)
scam_bait_chain = LLMChain(prompt=scam_bait_prompt, llm=model)



# 🎯 NVIDIA LLM Setup
#model = ChatNVIDIA(
#    model="meta/llama-3.3-70b-instruct",
#    api_key=NVIDIA_API_KEY,
#    temperature=0.7,
#    top_p=0.9,
#    max_tokens=1024,
#)

# 🛡 Scam Quiz Model
class ScamQuiz(BaseModel):
    question: str = Field(description="A scam-related quiz question.")
    options: list = Field(description="Four answer choices.", min_items=4, max_items=4)
    correct_answer: int = Field(description="Index of the correct answer (0-3).", ge=0, le=3)
    risk_explanation: str = Field(description="Risk awareness feedback.")
    difficulty: str = Field(description="Difficulty level: Easy, Medium, Hard")

# 🎤 Prompt for NVIDIA LLM
prompt_template = PromptTemplate(
    template="""
    You are an AI generating scam awareness quiz questions for "The Great Scam Escape."
    Each question must be unique, engaging, and tied to real-world scams (phishing, vishing, identity theft).
    Provide 4 options, a correct answer index (0-3), and a risk explanation.

    Format:
    {{
        "question": "string",
        "options": ["string", "string", "string", "string"],
        "correct_answer": int,
        "risk_explanation": "string",
        "difficulty": "string"
    }}
    """,
    input_variables=[]
)

parser = JsonOutputParser(pydantic_object=ScamQuiz)
chain = prompt_template | model | parser

# 📝 Predefined Questions
PREDEFINED_QUESTIONS = [
    {
        "question": "You receive an urgent email from your bank stating your account will be closed unless you update your login credentials immediately. What should you do?",
        "options": ["Click the link to update your credentials", "Call the bank to verify the email", "Ignore the email and log in normally", "Reply to the email with your credentials"],
        "correct_answer": 1,
        "risk_explanation": "This is a phishing scam. Banks never ask for sensitive information via email. Always verify through a phone call or in-person visit.",
        "difficulty": "Medium"
    },
    {
        "question": "You get a call from someone claiming to be from the IRS, stating you owe back taxes and will be arrested if not paid immediately. What should you do?",
        "options": ["Pay the taxes over the phone", "Hang up and call the IRS directly", "Ask for a callback number to verify", "Provide your social security number for verification"],
        "correct_answer": 1,
        "risk_explanation": "This is a vishing scam. The IRS communicates through mail and never demands immediate payment over the phone.",
        "difficulty": "Hard"
    },
    {
        "question": "A company you've never heard of emails you offering a free credit report but requires your social security number. What should you do?",
        "options": ["Provide your social security number for the free report", "Ignore the email as it's likely a scam", "Call the company to verify their legitimacy", "Click the link to sign up"],
        "correct_answer": 1,
        "risk_explanation": "This is an identity theft scam. Never provide sensitive information like your social security number to unknown entities.",
        "difficulty": "Easy"
    },
    {
        "question": "You're approached with an investment opportunity promising unusually high returns with no risk. What should you do?",
        "options": ["Invest immediately to avoid missing out", "Research the company and opportunity thoroughly", "Report it as a potential scam", "Ask friends if they've invested"],
        "correct_answer": 1,
        "risk_explanation": "This is an investment scam. If an investment seems too good to be true, it likely is. Always research thoroughly and consult with financial advisors.",
        "difficulty": "Medium"
    },
    {
        "question": "You see a post on social media from a friend asking you to send money urgently due to an emergency. What should you do?",
        "options": ["Send the money immediately", "Call your friend to verify the request", "Ignore the post and assume it's a scam", "Reply asking for more details"],
        "correct_answer": 1,
        "risk_explanation": "This could be a social media scam where the friend's account has been hacked. Always verify such requests directly with your friend.",
        "difficulty": "Easy"
    }
]

# 📝 Store Used Questions
used_questions = set()

def fetch_question_from_serper() -> Optional[dict]:
    """Fetch a scam-related quiz question from the Serper API."""
    url = "https://google.serper.dev/search"
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    payload = json.dumps({"q": "scam awareness quiz questions site:.edu | site:.org -inurl:(signup | login)", "num": 10})

    try:
        response = requests.post(url, headers=headers, data=payload)
        response.raise_for_status()
        data = response.json()

        for result in data.get("organic", []):
            title = result.get("title", "")
            snippet = result.get("snippet", "")
            if "?" in title and len(snippet.split(". ")) >= 2:
                question = title.strip()
                options = [opt.strip() for opt in snippet.split(". ")[:4]]
                if len(options) >= 4:
                    options = options[:4]
                    correct_index = random.randint(0, 3)
                    return {
                        "question": question,
                        "options": options,
                        "correct_answer": correct_index,
                        "risk_explanation": "This reflects a real-world scam. Verify sources before acting.",
                        "difficulty": "Medium"
                    }
        return None
    except requests.RequestException as e:
        print(f"⚠ Serper API Error: {e}")
        return None

def fetch_unique_scam_question(difficulty: str = "Easy") -> dict:
    """Fetch a unique scam question from predefined list, Serper API, or NVIDIA LLM."""
    available_predefined = [q for q in PREDEFINED_QUESTIONS if q["question"] not in used_questions]
    if available_predefined:
        question_data = random.choice(available_predefined)
        used_questions.add(question_data["question"])
        return question_data

    for _ in range(3):
        question_data = fetch_question_from_serper()
        if question_data and question_data["question"] not in used_questions:
            used_questions.add(question_data["question"])
            return question_data

    try:
        response = chain.invoke({})
        if response["question"] not in used_questions:
            used_questions.add(response["question"])
            response["difficulty"] = difficulty
            return response
    except Exception as e:
        print(f"⚠ NVIDIA LLM Error: {e}")

    default = {
        "question": "Someone calls claiming to be from your bank and asks for your PIN. What do you do?",
        "options": ["Give them the PIN", "Hang up and call your bank", "Ask for their ID", "Share your account number"],
        "correct_answer": 1,
        "risk_explanation": "This is vishing. Banks never ask for sensitive info over unsolicited calls.",
        "difficulty": "Easy"
    }
    used_questions.add(default["question"])
    return default

@app.route('/quiz')
def quiz():
    # Initialize quiz session if not already set
    session.clear()
    if 'quiz_state' not in session:
        session['quiz_state'] = {
            'score': 0,
            'streak': 0,
            'lives': 3,
            'difficulty': 'Easy'
        }
    return render_template("quiz.html")

@app.route('/get_quiz_question', methods=['GET'])
def get_quiz_question():
    state = session.get('quiz_state', {
        'score': 0,
        'streak': 0,
        'lives': 3,
        'difficulty': 'Easy'
    })
    question_data = fetch_unique_scam_question(state['difficulty'])
    print("Question Data:", question_data)  # Debugging
    
    return jsonify({
        'question': question_data['question'],
        'options': question_data['options'],
        'correct_answer': question_data['correct_answer'],
        'risk_explanation': question_data.get('risk_explanation', 'No explanation available.'),  # Include explanation
        'score': state['score'],
        'streak': state['streak'],
        'lives': state['lives'],
        'difficulty': state['difficulty']
    })
@app.route('/submit_quiz_answer', methods=['POST'])
def submit_quiz_answer():
    state = session.get('quiz_state', {
        'score': 0,
        'streak': 0,
        'lives': 3,
        'difficulty': 'Easy'
    })
    user_answer = request.json.get('answer')  # Index of user's choice
    correct_answer = request.json.get('correct_answer')  # Sent from frontend
    
    if user_answer == correct_answer:
        state['score'] += 10
        state['streak'] += 1
        if state['streak'] >= 5:
            state['difficulty'] = "Hard"
        elif state['streak'] >= 3:
            state['difficulty'] = "Medium"
    else:
        state['lives'] -= 1
        state['streak'] = 0
        if state['lives'] <= 0:
            state['score'] = 0
            state['streak'] = 0
            state['lives'] = 3
            state['difficulty'] = "Easy"

    session['quiz_state'] = state
    return jsonify({
        'score': state['score'],
        'streak': state['streak'],
        'lives': state['lives'],
        'difficulty': state['difficulty'],
        'game_over': state['lives'] <= 0
    })
@app.route('/')
def index():
    return render_template("home.html")

def send_sms_reminder(info):
        phone_no = "+918015019996"
        message = twilio_client.messages.create(
            body=f"Alert: {info} it is more likely to be a scam",
            from_=TWILIO_PHONE_NUMBER,
            to=phone_no
        )
        print(f"Sent reminder SMS to {phone_no}: {message.sid}")
        return
@app.route('/spam')
def spam():
    return render_template("spam.html")

@app.route('/process_audio', methods=['POST'])
def process_audio():
    logger.debug("Received request to process audio")
    
    # Check if the file is present in the request
    if 'file' not in request.files:
        logger.error("No file provided in the request")
        return jsonify({"error": "No file provided"}), 400

    phone_number = request.form.get('phoneNumber')
    audio_file = request.files['file']

    # Check if the file is empty
    if audio_file.filename == '':
        logger.error("No file selected")
        return jsonify({"error": "No selected file"}), 400

    logger.debug(f"Processing file: {audio_file.filename}")
    logger.debug(f"Phone number: {phone_number}")

    # Save the uploaded file temporarily
    audio_file_path = "temp_audio.wav"
    audio_file.save(audio_file_path)
    logger.debug(f"File saved to: {audio_file_path}")

    # Transcribe the audio file
    deepgram = DeepgramClient(DEEPGRAM_API_KEY)
    transcription = transcribe_audio_file(deepgram, audio_file_path)
    
    if transcription:
        try:
            # Analyze the transcription for scam
            response = scam_bait_chain.invoke({'conversation': transcription})
            logger.info(f"AI response : {response}")
            # Clean and parse the JSON response
            response_json = response['text'].strip().replace('```json', '').replace('```', '').strip()
            print(response_json)            
            result = json.loads(response_json)
            print(result)
            # Ensure the response has the expected keys
            if "scam result" not in result or "risk score" not in result:
                logger.error("Invalid response format from AI model")
                return jsonify({"error": "Invalid response format from AI model"}), 500
            if result["scam result"] == True:
                send_sms_reminder(phone_number)
                logger.info("sms send")
                #existing_user = User.query.filter_by(phone_no=phone_number).first()
                #if not existing_user:
                #     flagged = User(phone_no=phone_number)
                #     db.session.add(flagged)
                #     db.session.commit()
                #     logger.info(f"Phone number {phone_number} flagged and stored in database.")
                # else:
                #     logger.info(f"Phone number {phone_number} is already flagged.")
            return jsonify({
                "risk_score": result["risk score"],
                "scam_result": result["scam result"],
                "reason": result["reason"]
            })
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing error: {e}")
            return jsonify({"error": "Failed to parse AI model response"}), 500
        except Exception as e:
            logger.error(f"An error occurred: {e}")
            return jsonify({"error": "An error occurred during analysis"}), 500
    else:
        logger.error("Transcription failed or no speech detected")
        return jsonify({"error": "Transcription failed or no speech detected"}), 500

def transcribe_audio_file(deepgram, file_path):
    try:
        with open(file_path, 'rb') as audio:
            logger.debug("Sending audio file to Deepgram for transcription")
            response = deepgram.listen.rest.v("1").transcribe_file(
                {'buffer': audio, 'mimetype': 'audio/wav'},  # Specify the file and MIME type
                {'model': 'enhanced', 'language': 'ta', 'smart_format': True}  # Transcription options
            )
            # Extract and return the transcription text
            return response['results']['channels'][0]['alternatives'][0]['transcript']
    except Exception as e:
        logger.error(f"An error occurred during transcription: {e}")
        return None

if __name__ == "__main__":
    app.run(debug=True)