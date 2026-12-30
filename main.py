

from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi import UploadFile, File, HTTPException, Form
from io import BytesIO
from pathlib import Path
import uuid
import fitz
from docx import Document
import os
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel
import chromadb
from typing import Dict, List
from database import engine, Base, SessionLocal
import models
from sqlalchemy import Column, Integer, String, DateTime

Base.metadata.create_all(bind=engine)

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("Gemini API key not found. Check your .env file.")

client = genai.Client(api_key=GEMINI_API_KEY)
import json
from datetime import datetime

app = FastAPI(
    title="DocuMind AI",
    description="Intelligent Document Management and AI Assistant",
    version="1.0.0"
)

# Allow communication with the frontend

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "https://documind-ai-frontend-ecru.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to DocuMind AI Backend!",
        "status": "Running successfully"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": "DocuMind AI"
    }

@app.get("/api/connection")
def frontend_connection():
    return {
        "message": "Frontend connected to DocuMind AI backend!",
        "connected": True
    }
# ======================================
# DOCUMIND AI DOCUMENT UPLOAD API
# ======================================

UPLOAD_DIR = Path(__file__).parent / "uploads"
# RAG Vector Database Setup
CHROMA_DIR = Path.home() / "DocuMind_AI_Data" / "chroma_db"

CHROMA_DIR.mkdir(parents=True, exist_ok=True)

chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))

document_collection = chroma_client.get_or_create_collection(
    name="documind_documents"
)
# RAG Text Chunking Function
def chunk_text(text, chunk_size=1000, overlap=150):
    chunks = []

    start = 0

    while start < len(text):
        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks
    # Gemini Embedding Function for Document Chunks
def generate_document_embedding(text):
    response = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config={
            "task_type": "RETRIEVAL_DOCUMENT"
        }
    )

    return response.embeddings[0].values


# Gemini Embedding Function for User Questions
def generate_query_embedding(question):
    response = client.models.embed_content(
        model="gemini-embedding-001",
        contents=question,
        config={
            "task_type": "RETRIEVAL_QUERY"
        }
    )

    return response.embeddings[0].values

# Create uploads folder if it does not exist
UPLOAD_DIR.mkdir(exist_ok=True)
HISTORY_FILE = Path("task_history.json")


def load_task_history():
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    return []


def save_task_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as file:
        json.dump(history, file, indent=4)

def add_task_history(task_type, filename, status="Completed"):
    task = {
        "task_id": str(uuid.uuid4()),
        "task_type": task_type,
        "filename": filename,
        "status": status,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    db = SessionLocal()

    try:
        record = models.TaskHistoryRecord(
            task_id=task["task_id"],
            task_type=task["task_type"],
            filename=task["filename"],
            status=task["status"],
            timestamp=datetime.strptime(
                task["timestamp"], "%Y-%m-%d %H:%M:%S"
            )
        )

        db.add(record)
        db.commit()

    except Exception as error:
        db.rollback()
        print(f"SQLite task history error: {error}")

    finally:
        db.close()

    return task


NOTIFICATIONS_FILE = Path("notifications.json")



def load_notifications():
    db = SessionLocal()

    try:
        records = db.query(models.NotificationRecord).order_by(
            models.NotificationRecord.id.desc()
        ).all()

        return [
            {
                "notification_id": record.notification_id,
                "title": record.title,
                "message": record.message,
                "type": record.type,
                "timestamp": record.timestamp.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ) if record.timestamp else None,
                "read": record.read
            }
            for record in records
        ]

    finally:
        db.close()


def save_notifications(notifications):
    db = SessionLocal()

    try:
        db.query(models.NotificationRecord).delete()

        for notification in notifications:
            record = models.NotificationRecord(
                notification_id=notification["notification_id"],
                title=notification["title"],
                message=notification["message"],
                type=notification.get("type", "Info"),
                timestamp=datetime.strptime(
                    notification["timestamp"], "%Y-%m-%d %H:%M:%S"
                ),
                read=notification.get("read", False)
            )

            db.add(record)

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def add_notification(title, message, notification_type="Info"):
    notification = {
        "notification_id": str(uuid.uuid4()),
        "title": title,
        "message": message,
        "type": notification_type,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "read": False
    }

    db = SessionLocal()

    try:
        record = models.NotificationRecord(
            notification_id=notification["notification_id"],
            title=notification["title"],
            message=notification["message"],
            type=notification["type"],
            timestamp=datetime.strptime(
                notification["timestamp"], "%Y-%m-%d %H:%M:%S"
            ),
            read=False
        )

        db.add(record)
        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

    return notification




@app.post("/api/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    # Allow only PDF and DOCX documents
    allowed_extensions = [".pdf", ".docx"]

    # Get the original filename safely
    original_filename = Path(file.filename).name
    file_extension = Path(original_filename).suffix.lower()

    if file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are allowed."
        )

    # Generate a unique filename
    unique_filename = f"{uuid.uuid4().hex}_{original_filename}"
    file_path = UPLOAD_DIR / unique_filename

    # Save uploaded document
    with open(file_path, "wb") as buffer:
        buffer.write(await file.read())

    # Save document metadata in SQLite
    db = SessionLocal()

    try:
        document_record = models.DocumentRecord(
            filename=unique_filename,
            original_filename=original_filename,
            file_type=file_extension
        )

        db.add(document_record)
        db.commit()

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Database saving failed: {str(e)}"
        )

    finally:
        db.close()

    # Automatically index the document in the background
    background_tasks.add_task(
        index_document,
        IndexDocumentRequest(filename=unique_filename)
    )

    # Add notification
    add_notification(
        title="Document Uploaded Successfully",
        message=f"Your document '{original_filename}' has been uploaded successfully.",
        notification_type="Success"
    )
    add_task_history(
    task_type="Document Upload",
    filename=file.filename,
    status="Completed"
)

    return {
        "message": "Document uploaded successfully!",
        "original_filename": original_filename,
        "saved_filename": unique_filename,
        "file_type": file_extension,
        "database_status": "Document metadata saved in SQLite",
        "indexing_status": "Indexing started automatically"
    }



    # ======================================
# DOCUMIND AI DOCUMENT TEXT EXTRACTION
# ======================================

@app.get("/api/extract/{filename}")
async def extract_document_text(filename: str):

    # Prevent access to files outside the uploads folder
    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    file_path = UPLOAD_DIR / filename

    # Check whether the document exists
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    file_extension = file_path.suffix.lower()

    try:

        # Extract text from PDF
        if file_extension == ".pdf":

            with fitz.open(file_path) as pdf:
                extracted_text = "\n".join(
                    page.get_text() for page in pdf
                )

        # Extract text from DOCX
        elif file_extension == ".docx":

            document = Document(file_path)

            extracted_text = "\n".join(
                paragraph.text
                for paragraph in document.paragraphs
            )

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported document format."
            )

        if not extracted_text.strip():
            return {
                "message": "No readable text found. The document may be scanned.",
                "filename": filename,
                "text": "",
                "character_count": 0
            }

        return {
            "message": "Text extracted successfully!",
            "filename": filename,
            "text": extracted_text,
            "character_count": len(extracted_text)
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Text extraction failed: {str(error)}"
        )
@app.get("/api/gemini-test")
def gemini_test():
    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents="Say: DocuMind AI Gemini connection is successful!"
        )

        return {
            "success": True,
            "response": response.text
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
class SummarizeRequest(BaseModel):
    filename: str
    length: str = "medium"
    style: str = "paragraph"


@app.post("/api/summarize")
async def summarize_document(request: SummarizeRequest):

    try:
        # Validate filename
        if Path(request.filename).name != request.filename:
            raise HTTPException(
                status_code=400,
                detail="Invalid filename."
            )

        # Extract text from uploaded document
        document_data = await extract_document_text(request.filename)

        document_text = document_data.get("text", "")

        if not document_text.strip():
            raise HTTPException(
                status_code=400,
                detail="No readable text found in this document."
            )

        # Limit document text
        document_text = document_text[:30000]

        # Summary length instructions
        length_instructions = {
            "short": "Write a concise summary with only the most important information.",
            "medium": "Write a balanced summary containing the main topic and important details.",
            "detailed": "Write a detailed summary covering the main topics, important facts, explanations, and conclusions."
        }

        # Summary style instructions
        style_instructions = {
            "paragraph": "Write the summary in clear, connected paragraphs.",
            "bullet": "Write the summary using bullet points.",
            "keypoints": "Present the most important key points as a numbered list with clear headings.",
            "executive": "Write a professional executive summary containing the purpose, main findings, and conclusions."
        }

        length_instruction = length_instructions.get(
            request.length.lower(),
            length_instructions["medium"]
        )

        style_instruction = style_instructions.get(
            request.style.lower(),
            style_instructions["paragraph"]
        )

        # Generate summary using Gemini
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=f"""
You are DocuMind AI, an intelligent document summarization assistant.

Summarize the uploaded document using the following instructions.

Summary Length:
{length_instruction}

Summary Style:
{style_instruction}

Rules:
- Use clear and professional language.
- Use only information from the uploaded document.
- Do not invent facts or information.
- Preserve important details and conclusions.

Document Filename:
{request.filename}

Document Content:
{document_text}

Generate the summary now.
"""
        )

        if not response.text:
            raise HTTPException(
                status_code=500,
                detail="Gemini did not generate a summary."
            )

        # Create notification
        add_notification(
            title="AI Summarization Completed",
            message=f"Your document '{request.filename}' has been summarized successfully.",
            notification_type="Success"
        )

        # Save task history
        add_task_history(
            task_type="Summarization",
            filename=request.filename,
            status="Completed"
        )

        return {
            "success": True,
            "filename": request.filename,
            "length": request.length,
            "style": request.style,
            "summary": response.text
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Summarization failed: {str(error)}"
        )
# ======================================
# DOCUMIND AI - ASK QUESTIONS ABOUT DOCUMENTS
# ======================================
class DocumentComparisonRequest(BaseModel):
    filename1: str
    filename2: str
class DocumentQuestionRequest(BaseModel):
    filename: str
    question: str
class IndexDocumentRequest(BaseModel):
    filename: str
class AgentRequest(BaseModel):
    filename: str
    task: str
    multi_step: bool = True  

class AgentMemoryRequest(BaseModel):
    filename: str
    question: str
    session_id: str
class QuestionGenerationRequest(BaseModel):
    filename: str
    question_type: str
    num_questions: int
    difficulty: str = "Medium"


# ==========================================
# DOCUMIND AI AGENT CONVERSATION MEMORY
# ==========================================

conversation_memory: Dict[str, List[Dict[str, str]]] = {}



@app.post("/api/ask-document")
async def ask_document(request: DocumentQuestionRequest):

    try:
        # Validate the document filename
        if Path(request.filename).name != request.filename:
            raise HTTPException(
                status_code=400,
                detail="Invalid filename."
            )

        # Validate the question
        if not request.question.strip():
            raise HTTPException(
                status_code=400,
                detail="Please enter a question."
            )

        # Extract text from the uploaded document
        document_data = await extract_document_text(request.filename)

        document_text = document_data.get("text", "")

        if not document_text.strip():
            raise HTTPException(
                status_code=400,
                detail="No readable text found in this document."
            )

        # Limit document text for this first version
        document_text = document_text[:30000]

        # Ask Gemini to answer using the document
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=f"""
You are DocuMind AI, a document question-answering assistant.

Answer the user's question using ONLY the information
provided in the document below.

Rules:
- Do not invent facts or use outside information.
- If the answer is not available in the document,
  clearly say: "The answer was not found in the document."
- Explain the answer in simple, clear language.
- Give a direct answer to the user's question.

DOCUMENT:
{document_text}

USER QUESTION:
{request.question}
"""
        )
        add_task_history(
    task_type="Document Q&A",
    filename=request.filename,
    status="Completed"
)
       

        return {
            "success": True,
            "filename": request.filename,
            "question": request.question,
            "answer": response.text
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Document question answering failed: {str(error)}"
        )
        # ======================================
# DOCUMIND AI - LIST UPLOADED DOCUMENTS
# ======================================




@app.get("/api/documents")
async def get_uploaded_documents():
    db = SessionLocal()

    try:
        # Sync any existing uploaded files that are not yet in SQLite
        for file_path in UPLOAD_DIR.iterdir():
            if not file_path.is_file():
                continue

            saved_filename = file_path.name

            existing = db.query(models.DocumentRecord).filter(
                models.DocumentRecord.filename == saved_filename
            ).first()

            if not existing:
                try:
                    uuid_part, original_filename = saved_filename.split("_", 1)
                    if len(uuid_part) != 32:
                        original_filename = saved_filename
                except ValueError:
                    original_filename = saved_filename

                db.add(models.DocumentRecord(
                    filename=saved_filename,
                    original_filename=original_filename,
                    file_type=file_path.suffix.lower()
                ))

        db.commit()

        # Retrieve document records from SQLite
        records = db.query(models.DocumentRecord).all()

        documents = [
            {
                "filename": record.filename,
                "display_name": record.original_filename
            }
            for record in records
            if (UPLOAD_DIR / record.filename).is_file()
        ]

        return {
            "success": True,
            "documents": documents
        }

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Could not retrieve documents: {str(error)}"
        )

    finally:
        db.close()


@app.delete("/api/documents/{filename}")
async def delete_document(filename: str):
    # Prevent directory traversal
    safe_filename = Path(filename).name

    file_path = UPLOAD_DIR / safe_filename
    db = SessionLocal()

    try:
        # Check whether document exists
        if not file_path.exists() or not file_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        # Delete uploaded file
        file_path.unlink()

        # Delete corresponding SQLite record
        record = db.query(models.DocumentRecord).filter(
            models.DocumentRecord.filename == safe_filename
        ).first()

        if record:
            db.delete(record)

        db.commit()

        return {
            "success": True,
            "message": "Document deleted successfully!",
            "filename": safe_filename
        }

    except HTTPException:
        raise

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Could not delete document: {str(error)}"
        )

    finally:
        db.close()


@app.post("/api/generate-questions")
async def generate_questions(request: QuestionGenerationRequest):

    # Locate the uploaded document
    saved_filename = Path(request.filename).name
    file_path = UPLOAD_DIR / saved_filename

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Uploaded document not found."
        )

    # Extract document text
    try:
        extension = file_path.suffix.lower()

        if extension == ".pdf":
            with fitz.open(file_path) as pdf:
                document_text = "\n".join(
                    page.get_text() for page in pdf
                )

        elif extension == ".docx":
            doc = Document(file_path)
            document_text = "\n".join(
                paragraph.text for paragraph in doc.paragraphs
            )

        elif extension == ".txt":
            document_text = file_path.read_text(
                encoding="utf-8"
            )

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported document format."
            )

        if not document_text.strip():
            raise HTTPException(
                status_code=400,
                detail="No readable text found in the document."
            )

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Document reading failed: {str(error)}"
        )
    # Create a personalized Gemini prompt
    prompt = f"""
You are DocuMind AI, an intelligent document-based question generation assistant.

Your task is to generate high-quality educational questions based entirely on the uploaded document and the user's preferences.

USER REQUIREMENTS:
- Question Type: {request.question_type}
- Difficulty Level: {request.difficulty}
- Number of Questions: {request.num_questions}

QUESTION GENERATION RULES:

1. Generate exactly {request.num_questions} questions.
2. Follow the selected question type strictly.
3. Adjust the complexity based on the requested difficulty.

DIFFICULTY LEVELS:

Easy:
- Test basic knowledge and understanding.
- Focus on definitions, facts, and simple concepts.
- Use straightforward language.

Medium:
- Test understanding, interpretation, and application.
- Include conceptual and explanatory questions.
- Require some reasoning.

Hard:
- Test advanced understanding, critical thinking, and analysis.
- Include challenging conceptual and application-based questions.
- Require deeper reasoning based on the document.

QUESTION TYPES:

Multiple Choice Questions:
- Provide four options (A, B, C, D).
- Clearly identify the correct answer.
- Include a short explanation.

Short Answer Questions:
- Ask focused questions.
- Provide concise answers.

Long Answer Questions:
- Ask detailed conceptual or analytical questions.
- Provide comprehensive answers.

True or False Questions:
- Generate clear statements.
- Provide the correct answer.
- Include a brief explanation.

Mixed Questions:
- Include a balanced combination of question types.
- Provide answers for all questions.

ADDITIONAL RULES:
- Number all questions sequentially.
- Avoid duplicate or repetitive questions.
- Provide answers after each question.
- Use clear and professional formatting.
- Base questions and answers strictly on the document.
- Do not invent information that is not supported by the document.
- If the document does not contain enough information, generate the best possible questions without introducing outside facts.
OUTPUT FORMAT:

Return the generated questions as a valid JSON array.

Each question must follow this structure:

{{
    "question_no": 1,
    "question": "Write the question here",
    "question_type": "Multiple Choice Questions",
    "options": {{
        "A": "Option A",
        "B": "Option B",
        "C": "Option C",
        "D": "Option D"
    }},
    "answer": "Correct answer",
    "explanation": "Brief explanation"
}}

Formatting rules:
- Return only the JSON array.
- Do not include markdown code fences.
- Include all fields for every question.
- For questions without options, set options to null.
- Keep question numbering sequential.
- Use the selected question type and difficulty.
- Ensure the JSON is valid and can be parsed programmatically.

UPLOADED DOCUMENT CONTENT:
{document_text}

Generate the questions now, following all user requirements.
"""

    
    # Generate questions using Gemini
    try:
        client = genai.Client(
            api_key=GEMINI_API_KEY
        )

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        generated_questions = response.text

        if not generated_questions:
            raise HTTPException(
                status_code=503,
                detail="Gemini returned an empty response. Please try again."
            )

        add_task_history(
            task_type="Question Generation",
            filename=saved_filename,
            status="Completed"
        )

        return {
            "success": True,
            "filename": saved_filename,
            "question_type": request.question_type,
            "difficulty": request.difficulty,
            "num_questions": request.num_questions,
            "generated_questions": generated_questions
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Question generation failed: {str(error)}"
        )

# ======================================
# DOCUMIND AI - RAG DOCUMENT INDEXING
# ======================================

@app.post("/api/rag/index-document")
async def index_document(request: IndexDocumentRequest):

    filename = request.filename

    # Validate filename
    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    saved_filename = Path(request.filename).name
    file_path = UPLOAD_DIR / saved_filename

    # Check whether the document exists
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    # Extract document text
    extracted_data = await extract_document_text(filename)

    if isinstance(extracted_data, dict):
        text = extracted_data.get("text", "")
    else:
        text = extracted_data

    if not isinstance(text, str) or not text.strip():
        raise HTTPException(
            status_code=400,
            detail="Document contains no readable text."
        )

    # Split document into smaller chunks
    chunks = chunk_text(text)

    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="No text chunks could be created."
        )

    embeddings = []
    ids = []
    metadatas = []

    # Generate embeddings for every chunk
    for index, chunk in enumerate(chunks):

        embedding = generate_document_embedding(chunk)

        embeddings.append(embedding)

        ids.append(f"{filename}_chunk_{index}")

        metadatas.append({
            "filename": filename,
            "chunk_index": index
        })

    # Remove old chunks if this document was indexed before
    document_collection.delete(
        where={"filename": filename}
    )

    # Store chunks and embeddings in ChromaDB
    document_collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return {
        "success": True,
        "message": "Document indexed successfully!",
        "filename": filename,
        "total_chunks": len(chunks)
    }


# ======================================
# DOCUMIND AI - RAG QUESTION ANSWERING
# ======================================

@app.post("/api/rag/ask")
async def rag_ask_document(request: DocumentQuestionRequest):

    filename = request.filename
    question = request.question

    # Validate filename
    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    # Validate question
    if not question.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a question."
        )

    # Check whether document exists
    file_path = UPLOAD_DIR / filename

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    # Check whether this document has indexed chunks
    indexed_chunks = document_collection.get(
        where={"filename": filename},
        include=["documents"]
    )

    if not indexed_chunks["ids"]:
        raise HTTPException(
            status_code=400,
            detail="Please index this document before asking questions."
        )

    # Generate embedding for the user's question
    question_embedding = generate_query_embedding(question)

    # Retrieve the most relevant document chunks
    number_of_results = min(4, len(indexed_chunks["ids"]))

    results = document_collection.query(
        query_embeddings=[question_embedding],
        n_results=number_of_results,
        where={"filename": filename}
    )

    retrieved_chunks = results["documents"][0]

    if not retrieved_chunks:
        raise HTTPException(
            status_code=404,
            detail="No relevant information found."
        )

    # Combine retrieved chunks into context
    context = "\n\n".join(
    [
        f"[Evidence {index + 1}]\n{chunk}"
        for index, chunk in enumerate(retrieved_chunks)
    ]
)

    # Ask Gemini using retrieved document content
    prompt = f"""
You are DocuMind AI, an intelligent document assistant.

Answer the user's question using ONLY the retrieved
document sections below.

Rules:
- Do not invent facts.
- Do not use outside information.
- If the answer is not available in the retrieved sections,
  clearly say that the document does not contain enough
  information to answer the question.
- Explain the answer in simple, clear language.
- Give a direct answer to the user's question.

Retrieved Document Sections:
{context}

User Question:
{question}

Answer:
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )
    add_task_history(
    task_type="RAG Document Q&A",
    filename=filename,
    status="Completed"
)

    return {
    "success": True,
    "filename": filename,
    "question": question,
    "answer": response.text,
    "retrieved_chunks": len(retrieved_chunks),
    "evidence": [
        {
            "source": filename,
            "section": f"Retrieved Evidence {index + 1}",
            "content": chunk
        }
        for index, chunk in enumerate(retrieved_chunks)
    ]
}

def plan_agent_tasks(user_task: str):

    planner_prompt = f"""
You are the task planner for DocuMind AI.

Break the user's request into one or more tasks.

Allowed task types:
- summarization
- question_generation
- document_analysis
- question_answering
- report_generation

Rules:
- Return ONLY task names separated by commas.
- Use only the allowed task names.
- Choose multiple tasks when the user requests multiple actions.
- Keep the tasks in a logical order.
- Do not add unnecessary tasks.

User request:
{user_task}

Task plan:
"""

    
    # Detect report generation requests directly
    if "report" in user_task.lower():
        return ["report_generation"]

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=planner_prompt
    )

    planned_tasks = [
        task.strip().lower()
        for task in response.text.split(",")
        if task.strip()
    ]

    allowed_tasks = {
        "summarization",
        "question_generation",
        "document_analysis",
        "question_answering",
        "report_generation"
    }

    planned_tasks = [
        task for task in planned_tasks
        if task in allowed_tasks
    ]

    if not planned_tasks:
        planned_tasks = ["document_analysis"]

    return planned_tasks

def generate_document_report(text: str):

    report_prompt = f"""
You are DocuMind AI, an intelligent document analysis agent.

Generate a professional report based ONLY on the document below.

Include these sections:

1. Document Overview
2. Key Findings
3. Important Information
4. Potential Issues or Missing Details
5. Recommendations
6. Conclusion

Rules:
- Do not invent facts.
- If information is missing, clearly mention it.
- Use clear and professional language.
- Format the report using headings and bullet points.

Document Content:
{text}

AI Report:
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=report_prompt
    )

    return response.text

# ======================================
# DOCUMIND AI - AI REPORT GENERATION API
# ======================================

@app.post("/api/generate-report")
async def generate_ai_report(
    files: List[UploadFile] = File(...),
    report_type: str = Form(...),
    report_length: str = Form("Standard"),
    instructions: str = Form("")
):

    try:

        # Validate report type
        if not report_type.strip():
            raise HTTPException(
                status_code=400,
                detail="Please select a report type."
            )

        # Validate report length
        allowed_lengths = ["Brief", "Standard", "Detailed"]

        if report_length not in allowed_lengths:
            raise HTTPException(
                status_code=400,
                detail="Invalid report length."
            )

        if not files:
            raise HTTPException(
                status_code=400,
                detail="Please upload at least one document."
            )

        document_contents = []

        # Process each uploaded document
        for file in files:

            original_filename = Path(file.filename).name
            extension = Path(original_filename).suffix.lower()

            allowed_extensions = [".pdf", ".docx", ".txt"]

            if extension not in allowed_extensions:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported file format: {original_filename}"
                )

            file_bytes = await file.read()

            # Validate individual file size (10 MB)
            if len(file_bytes) > 10 * 1024 * 1024:
                raise HTTPException(
                    status_code=400,
                    detail=f"{original_filename} exceeds the 10 MB limit."
                )

            # Extract text from PDF
            if extension == ".pdf":

                with fitz.open(
                    stream=file_bytes,
                    filetype="pdf"
                ) as pdf:

                    extracted_text = "\n".join(
                        page.get_text()
                        for page in pdf
                    )

            # Extract text from DOCX
            elif extension == ".docx":

                document = Document(
                    BytesIO(file_bytes)
                )

                extracted_text = "\n".join(
                    paragraph.text
                    for paragraph in document.paragraphs
                )

            # Extract text from TXT
            else:

                extracted_text = file_bytes.decode(
                    "utf-8",
                    errors="replace"
                )

            if not extracted_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"No readable text found in {original_filename}."
                )

            document_contents.append(
                f"""
DOCUMENT: {original_filename}

CONTENT:
{extracted_text[:30000]}
"""
            )

        # Combine all document contents
        combined_text = "\n\n".join(document_contents)

        # Report length instructions
        length_instructions = {
            "Brief": "Generate a concise report with the most important findings.",
            "Standard": "Generate a balanced report with sufficient explanation of all important sections.",
            "Detailed": "Generate a comprehensive report with detailed explanations, findings, observations, and recommendations."
        }

        # Generate AI report using Gemini
        prompt = f"""
You are DocuMind AI, an intelligent document analysis agent.

Generate a professional {report_type} using ONLY the information
provided in the uploaded documents.

Report Length:
{length_instructions[report_length]}

Required Report Sections:

1. Report Title
2. Executive Summary
3. Document Overview
4. Key Findings
5. Important Information
6. Analysis and Observations
7. Potential Issues or Missing Details
8. Recommendations
9. Conclusion

Additional Instructions:
{instructions if instructions.strip() else "No additional instructions."}

Rules:
- Use professional and clear language.
- Use headings and bullet points where appropriate.
- Analyze the actual contents of the uploaded documents.
- Do not invent facts, statistics, or information.
- Clearly mention when information is missing.
- If multiple documents are provided, analyze information from all of them.
- Identify similarities or contradictions when relevant.
- Follow the requested report type and length.

UPLOADED DOCUMENT CONTENT:

{combined_text[:60000]}

Generate the report now.
"""

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        if not response.text:
            raise HTTPException(
                status_code=500,
                detail="Gemini did not generate a report."
            )
        add_task_history(
    task_type="AI Report Generation",
    filename=", ".join(
        Path(file.filename).name for file in files
    ),
    status="Completed"
)
        add_notification(
            title="AI Report Generated Successfully",
            message=f"Your {report_type} report has been generated using {len(files)} document(s).",
            notification_type="Success"
        )

        return {
            "success": True,
            "report_type": report_type,
            "report_length": report_length,
            "document_count": len(files),
            "document_names": [
                Path(file.filename).name
                for file in files
            ],
            "report": response.text
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"AI report generation failed: {str(error)}"
        )

def compare_documents(text1, text2):

    prompt = f"""
You are an expert AI document comparison assistant.

Compare the following two documents carefully.

DOCUMENT 1:
{text1}

DOCUMENT 2:
{text2}

Provide a detailed comparison with these sections:

1. Overview of Document 1
2. Overview of Document 2
3. Key Similarities
4. Key Differences
5. Important Information Present in Document 1 but Missing in Document 2
6. Important Information Present in Document 2 but Missing in Document 1
7. Final Comparison and Conclusion

Instructions:
- Use only information provided in the documents.
- Do not invent facts.
- Clearly explain similarities and differences.
- If information is unavailable, state that.
- Make the response professional and easy to understand.
"""

    response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt
)

    return response.text




@app.post("/api/agent/run")
async def run_ai_agent(request: AgentRequest):

    filename = request.filename
    task = request.task.strip()

    # Validate filename
    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    # Validate task
    if not task:
        raise HTTPException(
            status_code=400,
            detail="Please provide a task for the AI Agent."
        )

    # Check whether document exists
    file_path = UPLOAD_DIR / filename

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    # Create the task plan
    planned_tasks = plan_agent_tasks(task)

    # Store results of every executed task
    task_results = []

    # Extract document text once for tasks that need it
    extracted_data = await extract_document_text(filename)

    if isinstance(extracted_data, dict):
        document_text = extracted_data.get("text", "")
    else:
        document_text = extracted_data

    if not isinstance(document_text, str) or not document_text.strip():
        raise HTTPException(
            status_code=400,
            detail="Document contains no readable text."
        )

    # Execute tasks in planned order
    for task_type in planned_tasks:

        if task_type == "question_answering":

            result = await rag_ask_document(
                DocumentQuestionRequest(
                    filename=filename,
                    question=task
                )
            )

            agent_result = result["answer"]

        elif task_type == "summarization":

            summary_prompt = f"""
Summarize the following document clearly.

Include:
- Main topic
- Important points
- Key conclusions

Use only the provided document.
Do not invent facts.

Document content:
{document_text}

Summary:
"""

            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=summary_prompt
            )

            agent_result = response.text

        elif task_type == "question_generation":

            question_prompt = f"""
Generate 10 useful questions based ONLY on this document.

Document:
{document_text}

Questions:
"""

            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=question_prompt
            )

            agent_result = response.text

        elif task_type == "document_analysis":

            analysis_prompt = f"""
Analyze the following document.

Provide:
- Main purpose
- Key information
- Important findings
- Potential limitations
- Overall conclusion

Use only the provided document.
Do not invent facts.

Document:
{document_text}

Analysis:
"""

            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=analysis_prompt
            )

            agent_result = response.text

        elif task_type == "report_generation":

            agent_result = generate_document_report(
                document_text
            )


        else:
            continue

        # Save the result of the completed task
        task_results.append({
            "task_type": task_type,
            "result": agent_result
        })
    add_notification(
        title="AI Agent Task Completed",
        message=f"Agent successfully completed {len(task_results)} task(s) for '{filename}'.",
        notification_type="Success"
    )
    add_task_history(
    task_type="AI Agent Run",
    filename=filename,
    status="Completed"
)


    return {
        "success": True,
        "agent": "DocuMind Autonomous AI Agent",
        "filename": filename,
        "user_request": task,
        "multi_step_enabled": request.multi_step,
        "task_plan": planned_tasks,
        "completed_tasks": len(task_results),
        "results": task_results
    }

@app.post("/api/agent/chat")
async def agent_chat(request: AgentMemoryRequest):

    filename = request.filename
    question = request.question.strip()
    session_id = request.session_id.strip()

    # Validate filename
    if Path(filename).name != filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    # Validate question
    if not question:
        raise HTTPException(
            status_code=400,
            detail="Please enter a question."
        )

    # Validate session ID
    if not session_id:
        raise HTTPException(
            status_code=400,
            detail="Session ID is required."
        )

    # Check whether document exists
    file_path = UPLOAD_DIR / filename

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    # Create memory for this conversation if needed
    if session_id not in conversation_memory:
        conversation_memory[session_id] = []

    # Retrieve previous conversation history
    history = conversation_memory[session_id]

    # Build conversation context
    previous_conversation = "\n".join(
        [
            f"User: {item['question']}\nAssistant: {item['answer']}"
            for item in history
        ]
    )

    # Retrieve document chunks using RAG
    indexed_chunks = document_collection.get(
        where={"filename": filename},
        include=["documents"]
    )

    if not indexed_chunks["ids"]:
        raise HTTPException(
            status_code=400,
            detail="Please index this document before chatting."
        )

    # Generate question embedding
    question_embedding = generate_query_embedding(question)

    # Search relevant document sections
    number_of_results = min(4, len(indexed_chunks["ids"]))

    results = document_collection.query(
        query_embeddings=[question_embedding],
        n_results=number_of_results,
        where={"filename": filename}
    )

    retrieved_chunks = results["documents"][0]

    context = "\n\n".join(retrieved_chunks)

    # Ask Gemini using document context and conversation memory
    prompt = f"""
You are DocuMind AI, an intelligent document assistant.

Answer using ONLY the provided document context.

Use conversation history to understand follow-up questions.

Rules:
- Do not invent facts.
- If the document does not contain the answer, say so.
- Give clear and simple answers.
- Understand references to previous answers.

Document Context:
{context}

Previous Conversation:
{previous_conversation}

Current Question:
{question}

Answer:
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    answer = response.text

    # Save conversation to memory
    history.append({
        "question": question,
        "answer": answer
    })
    add_task_history(
    task_type="AI Agent Chat",
    filename=filename,
    status="Completed"
)
    add_notification(
        title="AI Agent Chat Completed",
        message=f"DocuMind AI answered your question about '{filename}'.",
        notification_type="Success"
    )

    return {
        "success": True,
        "filename": filename,
        "session_id": session_id,
        "question": question,
        "answer": answer,
        "memory_messages": len(history)
    }


@app.post("/api/compare-documents")
async def compare_uploaded_documents(
    request: DocumentComparisonRequest
):
    file1_path = UPLOAD_DIR / request.filename1
    file2_path = UPLOAD_DIR / request.filename2

    # Check whether both documents exist
    if not file1_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Document 1 not found."
        )

    if not file2_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Document 2 not found."
        )

    # Extract text from PDF or DOCX
    def extract_comparison_text(file_path):

        extension = file_path.suffix.lower()

        if extension == ".pdf":
            with fitz.open(file_path) as pdf:
                return "\n".join(
                    page.get_text()
                    for page in pdf
                )

        elif extension == ".docx":
            doc = Document(file_path)
            return "\n".join(
                paragraph.text
                for paragraph in doc.paragraphs
            )

        else:
            raise HTTPException(
                status_code=400,
                detail="Only PDF and DOCX documents are supported."
            )

    # Extract both documents
    text1 = extract_comparison_text(file1_path)
    text2 = extract_comparison_text(file2_path)

    if not text1.strip() or not text2.strip():
        raise HTTPException(
            status_code=400,
            detail="One or both documents contain no extractable text."
        )

    # Generate AI comparison
    comparison = compare_documents(text1, text2)
    add_task_history(
    task_type="Document Comparison",
    filename=f"{request.filename1} vs {request.filename2}",
    status="Completed"
)
    add_notification(
    title="Document Comparison Completed",
    message=f"Successfully compared '{request.filename1}' and '{request.filename2}'.",
    notification_type="Success"
)

    return {
        "success": True,
        "document1": request.filename1,
        "document2": request.filename2,
        "comparison": comparison
    }

@app.get("/api/history")
async def get_task_history():
    db = SessionLocal()

    try:
        records = db.query(models.TaskHistoryRecord).order_by(
            models.TaskHistoryRecord.id.desc()
        ).all()

        history = [
            {
                "task_id": record.task_id,
                "task_type": record.task_type,
                "filename": record.filename,
                "status": record.status,
                "timestamp": record.timestamp.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ) if record.timestamp else None
            }
            for record in records
        ]

        return {
            "success": True,
            "total_tasks": len(history),
            "history": history
        }

    finally:
        db.close()

@app.get("/api/notifications")
async def get_notifications():
    notifications = load_notifications()

    return {
        "success": True,
        "total_notifications": len(notifications),
        "notifications": notifications
    }
@app.put("/api/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str):
    notifications = load_notifications()

    for notification in notifications:
        if notification["notification_id"] == notification_id:
            notification["read"] = True
            save_notifications(notifications)

            return {
                "success": True,
                "message": "Notification marked as read."
            }

    raise HTTPException(
        status_code=404,
        detail="Notification not found."
    )
@app.delete("/api/notifications/{notification_id}")
async def delete_notification(notification_id: str):
    notifications = load_notifications()

    updated_notifications = [
        notification for notification in notifications
        if notification["notification_id"] != notification_id
    ]

    if len(updated_notifications) == len(notifications):
        raise HTTPException(
            status_code=404,
            detail="Notification not found."
        )

    save_notifications(updated_notifications)

    return {
        "success": True,
        "message": "Notification deleted successfully."
    }    
@app.post("/api/notifications/test")
async def create_test_notification():
    notification = add_notification(
        title="DocuMind AI Test",
        message="Notifications are connected successfully!",
        notification_type="Info"
    )

    return {
        "success": True,
        "notification": notification
    }
