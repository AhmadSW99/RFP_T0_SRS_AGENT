# RFP to SRS Agent System

[![GitHub](https://img.shields.io/badge/GitHub-Repository-blue)](https://github.com/AhmadSW99/RFP_T0_SRS_AGENT)

An AI-powered multi-agent system that automatically converts Request for Proposal (RFP) documents into Software Requirements Specification (SRS) documents. The system uses specialized AI agents to generate different sections of the SRS document in formal Arabic, with human-in-the-loop approval at each stage.

## 🎯 Features

- **Multi-Agent Architecture**: Specialized agents for different SRS sections
- **Human-in-the-Loop**: Review and approve each section before proceeding
- **Arabic Language Support**: Optimized for formal Arabic technical documentation
- **Vector Database Integration**: Efficient RFP content retrieval using Chroma
- **Document Generation**: Automatic Word and PowerPoint output
- **RTL Formatting**: Built-in right-to-left text alignment for Arabic documents

## 📋 Table of Contents

- [Project Overview](#-project-overview)
- [Architecture](#-architecture)
- [Installation](#-installation)
- [Usage](#-usage)
- [Configuration](#-configuration)
- [Project Structure](#-project-structure)
- [Contributing](#-contributing)

## 🎯 Project Overview

This project transforms RFP documents (typically PDFs) into comprehensive SRS documents through a supervised multi-agent workflow. Each agent specializes in generating a specific section of the SRS:

- **Introduction Agent**: Creates the introduction section (المقدمة)
- **Functional Requirements Agent**: Generates functional requirements (المتطلبات الوظيفية)
- **Compliance Agent**: Produces compliance and constraints sections (القيود والامتثال)

## 🏗️ Architecture

### Supervisor Pattern

The system uses a **supervisor pattern** where a central orchestrator (`Super.py`) manages the workflow:

```
START → Supervisor → Agent → Human Review → Supervisor → Next Agent → ... → END
```

### Agent Workflow

Each agent follows this pattern:

1. **Retrieval**: Uses `retriever_tool` to search RFP vector database
2. **Generation**: LLM generates section content in formal Arabic
3. **Documentation**: Saves to Word document and creates PowerPoint summary
4. **Routing**: Returns to supervisor for next stage

### Human-in-the-Loop

After each agent completes:
- Output is displayed
- User can **approve** (y) → proceed to next stage
- User can **revise** (n) → provide feedback → agent re-runs

## 📁 Project Structure

```
RFP_T0_SRS_AGENT/
├── Super.py                          # Main supervisor orchestrator (ENTRY POINT)
├── prepare.py                        # RFP document preparation & vectorization
├── agents/
│   ├── Introduction.py              # Introduction section agent
│   ├── Functional_Requirements.py  # Functional requirements agent
│   └── Compliance.py                # Compliance/constraints agent
├── RFP_db/                          # Vector database for RFP content (generated)
├── srs_db/                          # Vector database for SRS content (generated)
├── .env.example                     # Environment variables template
├── .gitignore                       # Git ignore file
└── requirements.txt                 # Python dependencies
```

## 🚀 Installation

### Prerequisites

- Python 3.8 or higher
- OpenAI API key ([Get one here](https://platform.openai.com/api-keys))

### Step 1: Clone the Repository

```bash
git clone https://github.com/AhmadSW99/RFP_T0_SRS_AGENT.git
cd RFP_T0_SRS_AGENT
```

### Step 2: Install Dependencies

```bash
pip install langchain langgraph langchain-openai langchain-chroma
pip install python-docx python-pptx
pip install docling docling-core
pip install dspy-ai
pip install python-dotenv
pip install docx2txt
```

Or install from the requirements file:

```bash
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and add your OpenAI API key:
   ```env
   OPENAI_API_KEY=sk-your-actual-api-key-here
   ```

**⚠️ Important**: Never commit your `.env` file to version control. It's already included in `.gitignore`.

## 📖 Usage

### Step 1: Prepare RFP Document

First, convert your RFP document into a searchable vector database:

1. Update the `input_doc_path` in `prepare.py` (line 14) to point to your RFP file
2. Run the preparation script:
   ```bash
   python prepare.py
   ```

This will:
- Load and extract text from your document
- Split the document into chunks
- Create embeddings using OpenAI
- Store in vector database (`RFP_db/` or `srs_db/`)

### Step 2: Run the Main Workflow

Execute the supervisor workflow:

```bash
python Super.py
```

The workflow will:
1. Prompt you for your goal/topic
2. Call Introduction agent → Human review
3. Call Functional Requirements agent → Human review
4. Call Compliance agent → Human review
5. Apply RTL formatting automatically
6. Generate final `demoF_rtl.docx`

### Step 3: Review Output

Generated files:
- **`demoF1.docx`**: Complete SRS document with all sections
- **`demoF1.pptx`**: PowerPoint summary of each section
- **`demoF_rtl.docx`**: Final RTL-formatted document

## ⚙️ Configuration

### Model Configuration

Agents use `openai:gpt-5-mini` by default. To change the model:

1. Edit `init_chat_model("openai:gpt-5-mini")` in agent files
2. For DSPy agents, edit `dspy.configure(lm=dspy.LM('openai/gpt-5', ...))`

**Note**: If `gpt-5-mini` is not available, use `gpt-4o-mini` or another available model.

### Database Configuration

- **RFP Database**: `./RFP_db` (collection: `RFP_collection`)
- **SRS Database**: `./srs_db` (collection: `srs_collection`)
- **Embedding Model**: `text-embedding-3-large`

### Document Paths

Update these paths in the code as needed:
- Input RFP: `prepare.py` (line 14)
- Output Word: `demoF1.docx`
- Output PowerPoint: `demoF1.pptx`
- Final RTL: `demoF_rtl.docx`

## 📝 Agent Details

### Introduction Agent

- **File**: `agents/Introduction.py`
- **Purpose**: Generate SRS Introduction section
- **Retrieval**: Searches for Arabic keywords (مقدمة, نظرة عامة, etc.)
- **Output Sections**:
  - هدف الوثيقة (Document Purpose)
  - خلفية المشروع (Project Background)
  - نطاق النظام (System Scope)
  - الجمهور المستهدف (Target Audience)
  - التعاريف والمصطلحات (Definitions)
  - المراجع (References)
  - الافتراضات والقيود (Assumptions & Constraints)
  - العناصر خارج النطاق (Out of Scope)
  - نظرة عامة على الوثيقة (Document Overview)

### Functional Requirements Agent

- **File**: `agents/Functional_Requirements.py`
- **Purpose**: Generate functional requirements section
- **Features**: Uses DSPy for dynamic prompt generation
- **Output**: Functional, non-functional, user, system, and interface requirements

### Compliance Agent

- **File**: `agents/Compliance.py`
- **Purpose**: Generate compliance and constraints section
- **Output**: Technical, business, regulatory, operational, and security constraints

## 🔧 Key Technologies

- **LangGraph**: Agent orchestration and workflow management
- **LangChain**: LLM integration and tool calling
- **DSPy**: Dynamic prompt generation (used in Functional_Requirements and Compliance)
- **Chroma**: Vector database for RFP/SRS content retrieval
- **Docling**: PDF to markdown conversion
- **python-docx**: Word document generation
- **python-pptx**: PowerPoint presentation generation
- **OpenAI**: LLM for content generation

## 🤝 Contributing

Contributions are welcome! When adding new agents:

1. Follow the pattern in existing agent files
2. Add agent wrapper function in `Super.py`
3. Register node in `build_graph()`
4. Add to `all_stages` list in `supervisor_node()`
5. Update workflow edges

### Development Workflow

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## ⚠️ Known Issues

1. **Model Name**: Some files reference `gpt-5-mini` which may need to be updated to available OpenAI models (e.g., `gpt-4o-mini`)
2. **Hardcoded Paths**: Some file paths are hardcoded and may need adjustment for your environment
3. **DSPy Usage**: Only `Functional_Requirements.py` and `Compliance.py` use DSPy; `Introduction.py` uses static prompts

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🔗 Repository

**GitHub Repository**: [https://github.com/AhmadSW99/RFP_T0_SRS_AGENT](https://github.com/AhmadSW99/RFP_T0_SRS_AGENT)

## 🙏 Acknowledgments

- Built with [LangGraph](https://github.com/langchain-ai/langgraph) and [LangChain](https://github.com/langchain-ai/langchain)
- Uses [OpenAI](https://openai.com/) for language model capabilities
- Vector database powered by [Chroma](https://www.trychroma.com/)

---

**Note**: This system is designed for Arabic-language RFP to SRS conversion. The agents are specifically tuned for formal Arabic technical documentation.
