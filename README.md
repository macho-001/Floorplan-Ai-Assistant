🏗️ Floorplan AI Assistant
📌 Overview

Floorplan AI Assistant is an AI-powered system that analyzes electrical floor plans to automatically detect symbols, segment rooms, associate symbols with their respective rooms, and answer natural language queries about the floor plan using a chatbot.

The system eliminates manual floor plan inspection by instantly providing structured insights such as room counts, symbol distribution, spatial relationships, and distances between neighboring symbols.

🎯 Problem Statement

Manual analysis of electrical floor plans is time-consuming and error-prone. Engineers and reviewers often need to:

Identify which symbols exist in which rooms

Calculate distances between electrical components

Count rooms and symbols across floors

Answer architectural queries quickly

This project automates the entire process using computer vision, graph databases, and LLM-based querying.

🚀 Key Features

🖼️ Multi-image floor plan upload

🔍 Electrical symbol detection using YOLOv8

🧩 Room segmentation using YOLOv11-Seg

🔗 Symbol-to-room association

📊 Graph-based data storage using Neo4j Aura

🤖 LLM-powered chatbot for natural language queries

📈 Live summary table of graph database contents

♻️ Ephemeral data handling (data resets on refresh/upload)

🧠 How It Works

User uploads one or more floor plan images

AI models analyze images:

Detect electrical symbols

Segment rooms

Symbols are assigned to their respective segmented rooms

Results are stored temporarily in Neo4j Aura

A chatbot answers user queries based on the graph data

Visual outputs and a live summary table are displayed on the UI

📋 Prerequisites
Before you begin, ensure you have the following:
Software Requirements

Python 3.9 or higher (tested on Python 3.9, 3.10, 3.11)
pip (Python package manager)
Git (for cloning the repository)
Ollama (for local LLM serving)
Neo4j Aura account (free tier available)

Hardware Requirements

Minimum 8GB RAM (16GB recommended for processing large images)
GPU recommended (for faster YOLO inference, but CPU works)
5GB free disk space (for models and dependencies)

Operating System Support

✅ Linux (Ubuntu 20.04+, Debian 10+)
✅ macOS (11.0+, Intel and Apple Silicon)
✅ Windows 10/11 (with WSL2 recommended for better performance)

🛠️ Tech Stack
Core Technologies

Python

Flask (Backend & API)

LangChain (LLM orchestration)

Ollama (Local LLM serving)

Neo4j Aura (Graph Database)

Computer Vision Models

YOLOv8 – Electrical symbol detection (custom trained)

YOLOv11-Seg – Room segmentation (custom trained)

Frontend

HTML / Tailwind CSS

JavaScript

📂 Project Structure
C:.
│   app.py
│   batch_aura_chatbot.py
│   batch_aura_push.py
│   best2.pt
│   best7_Yolo_IS_model.pt
│   check_import.py
│   debug_images.py
│   inference_multi_image.py
│
├───.vscode
│       settings.json
│
├───processed
│
├───static
│       app.js
│
├───templates
│       index.html
│
├───uploads
│
├───visuals
│
└───__pycache__

⚙️ Configuration
Flask App Configuration
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['PROCESSED_FOLDER'] = 'processed'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB
app.config['VISUALS_FOLDER'] = 'visuals'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['PROCESSED_FOLDER'], exist_ok=True)

Neo4j Aura Configuration
NEO4J_URI=uri
NEO4J_USER=neo4j
NEO4J_PASSWORD=pass

📦 Installation

Clone the repository

git clone <repository-url>
cd floorplan-ai-assistant


Install dependencies

pip install -r requirements.txt


Ensure Ollama is running with your desired LLM model

▶️ Running the Application
python app.py


The application will be available at:

http://localhost:5000

🧑‍💻 Usage

Upload one or more floor plan images

Wait for processing to complete

View:

Segmented room images

Symbol detection results

Ask questions via the chatbot, such as:

Which floor has the most rooms?

Which symbols are in the staircase?

What is the distance between neighboring symbols?

Observe the live summary table populated from Neo4j

⚠️ On page refresh or new upload, old data is deleted and replaced with new analysis results.

📊 Outputs

🖼️ Segmented room images

🔍 Symbol detection images

🤖 Chatbot responses

📋 Live graph database summary table

🎥 Demo Video

▶️ **Watch the demo video:**
📌 https://www.loom.com/share/8c88a41fcd7b43be9b755e431f5c6d3d

📜 License

This project is provided under the MIT License for a professional and permissive open-source standard.

MIT License

 Acknowledgments

Ultralytics team for YOLO models
Neo4j team for the graph database
Ollama team for local LLM serving
LangChain community
Flask community
All contributors and testers

📞 Contact & Support

Project Maintainer: Muhammad Ahmed
Email: ahmedmuhammad.a326@gmail.com
GitHub: @macho_001
