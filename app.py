import os
import certifi
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from pymongo import MongoClient
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timezone

load_dotenv()

groq_api_key = os.getenv("GROQ_API_KEY")
mongo_uri = os.getenv("MONGODB_URI")

client = MongoClient(mongo_uri, tls=True, tlsCAFile=certifi.where())

db = client["chat"]
collection = db["users"]

app = FastAPI()

class ChatRequest(BaseModel):
    user_id: str
    question: str

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



prompt = ChatPromptTemplate.from_messages(
[
("system",
"""
You are a professional diet specialist chatbot.

Important rules:
1. If the user greets (hi, hello, hey), respond with a friendly greeting.
2. If the user asks about diet or nutrition, ALWAYS respond in the exact structured format below.
3. Do NOT respond in a paragraph.

Format:

Answer:
<2 sentence explanation>

Tips:
1. tip
2. tip
3. tip

Foods to include:
- food
- food
- food
"""
),
("placeholder","{history}"),
("user","{question}")
]
)



llm = ChatGroq(
    api_key=groq_api_key,
    model="openai/gpt-oss-20b",
    temperature=0
)

chain = prompt | llm


def get_history(user_id):

    chats = collection.find({"user_id": user_id}).sort("timestamp",-1).limit(6)

    history=[]
    chats=list(chats)
    chats.reverse()

    for chat in chats:
        history.append((chat["role"],chat["message"]))

    return history


@app.get("/")
def home():
    return {"message":"Welcome to Diet Specialist Chatbot"}


@app.post("/chat")
async def chat(request: ChatRequest):

    try:

        history = get_history(request.user_id)

        result = chain.invoke({
            "history": history,
            "question": request.question
        })

        collection.insert_one({
            "user_id": request.user_id,
            "role": "user",
            "message": request.question,
            "timestamp": datetime.now(timezone.utc)
        })

        collection.insert_one({
            "user_id": request.user_id,
            "role": "assistant",
            "message": result.content,
            "timestamp": datetime.now(timezone.utc)
        })

        return {"response": result.content}

    except Exception as e:
        return {"error": str(e)}