import asyncio
from typing import TypedDict, Sequence, Annotated, Literal
from langchain_core.messages import BaseMessage, AIMessage, SystemMessage, HumanMessage
from langgraph.graph.message import add_messages
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from dotenv import load_dotenv
from langgraph.types import Command
from docx import Document
from pptx import Presentation
from langgraph.prebuilt import ToolNode
from langchain.tools import tool
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma
import os
import dspy


load_dotenv()

@tool
def retriever_tool(query: str) -> str:
    """
Retrieve Introduction section from RFP document.
Search for Arabic keywords that indicate introduction content.
Prompt: English | Keywords: Arabic | Purpose: Extract introduction section only.

Target Keywords:
- مقدمة (Introduction)
- المقدمة (The Introduction)
- نظرة عامة (Overview)
- تمهيد (Preface)
- الغرض من المشروع (Project Purpose)
- أهداف المناقصة (Tender Objectives)
- نبذة عن المشروع (Project Brief)
- الهدف العام (General Objective)
- وصف المشروع (Project Description)
- خلفية (Background)

Search Strategy:
1. Look for sections with headers containing above keywords
2. Extract full section under these headers
3. Priority: "مقدمة" or "المقدمة" as main indicator
4. Include 1-3 paragraphs following these keywords
5. Stop at next major section header

Return: Complete introduction text block for SRS processing."""

    try:
        embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
        vector_store = Chroma(
            collection_name="srs_collection",  # MUST MATCH SRS.py
            embedding_function=embeddings,
            persist_directory="./srs_db",
        )
        retriever = vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 5})
        
        docs = retriever.invoke(query)
        if not docs:
            return "No relevant story information found."
        
        results = ["Found relevant story excerpts:\n"]
        for i, doc in enumerate(docs, 1):
            results.append(f"Story Excerpt {i}:\n{doc.page_content}\n")
        
        return "\n".join(results)
    except Exception as e:
        return f"Error accessing story database: {str(e)}"


tools = [retriever_tool]
model = init_chat_model("openai:gpt-5-mini")
model_with_tools = init_chat_model("openai:gpt-5-mini").bind_tools(tools)
dspy.configure(lm=dspy.LM('openai/gpt-5', temperature=1.0, max_tokens=16000))

# System State
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


# DSPy Setup - Generate system prompts

# Define DSPy signature to GENERATE system prompt for Requirements
class SRSRequirementsPromptGenerator(dspy.Signature):
    """Generate a comprehensive system prompt for an SRS Requirements writer.
    
    The prompt should instruct an AI to act as an expert Software Requirements 
    Specification (SRS) writer who generates Requirements sections in formal Arabic.
    
    Include instructions for:
    1. Functional Requirements (المتطلبات الوظيفية) - What the system must do
    2. Non-Functional Requirements (المتطلبات غير الوظيفية) - Performance, security, usability
    3. User Requirements (متطلبات المستخدم) - User needs and expectations
    4. System Requirements (متطلبات النظام) - Technical specifications
    5. Interface Requirements (متطلبات الواجهات) - UI/UX and integration requirements
    
    Use clear, formal, structured Arabic suitable for technical documentation."""
    
    task_description = dspy.InputField(desc="Description of what the system prompt should accomplish")
    system_prompt = dspy.OutputField(desc="Complete system prompt for Requirements generation")

# Create DSPy predictor for generating prompts
requirements_prompt_generator = dspy.Predict(SRSRequirementsPromptGenerator)

# Nodes
def call_llm(state: AgentState) -> Command:
    """Main LLM node - uses retriever_tool to access the RFP"""
    messages = list(state['messages'])
    
    # Get the input from messages
    rfp_content = messages[-1].content if messages else ""
    
    # STEP 1: Use DSPy to GENERATE the system prompt
    prompt_result = requirements_prompt_generator(
        task_description="Generate instruction for the LLM to tell him how to create SRS Requirements section from RFP content in formal Arabic. The LLM should use the retriever_tool to fetch relevant requirements content from the RFP database first."
    )
    generated_system_prompt = prompt_result.system_prompt
    
    # STEP 2: Use the generated prompt with LangChain model
    messages_for_model = [
        SystemMessage(content=generated_system_prompt),
        HumanMessage(content=rfp_content)
    ]
    
    # STEP 3: Call LangChain model with tools
    response = model_with_tools.invoke(messages_for_model)
    
    # Check if tools were called
    if hasattr(response, "tool_calls") and response.tool_calls:
        # Let the routing handle tool execution
        return Command(update={"messages": [response]})
    
    # No tools called, proceed with document creation
    requirements_text = response.content
    
    # Save to Word document
    doc_path = 'demoF1.docx'
    if os.path.exists(doc_path):
        document = Document(doc_path)
    else:
        document = Document()
    document.add_heading('--Requirements--', 0)
    document.add_paragraph(requirements_text)
    document.save('demoF1.docx')
    
    # Create message with the result
    message = AIMessage(content=requirements_text)
    
    return Command(
        update={"messages": [message]},
    )

PPTX_PATH = "demoF1.pptx"

def save_last_llm_to_pptx(state):
    """Save the last message from LLM to PPTX"""
    messages = state['messages']
    if not messages:
        raise ValueError("No messages found in state.")
    
    last_message = messages[-1]
    
    # STEP 1: DSPy generates summarization system prompt
    class SummarizePromptGenerator(dspy.Signature):
        """Generate a system prompt for summarizing requirements in 5 concise bullet points in Arabic"""
        task_description = dspy.InputField()
        system_prompt = dspy.OutputField()
    
    summary_prompt_gen = dspy.Predict(SummarizePromptGenerator)
    summary_prompt_result = summary_prompt_gen(
        task_description="Summarize requirements in 5 concise bullet points in Arabic"
    )
    summary_system_prompt = summary_prompt_result.system_prompt
    
    # STEP 2: Use generated prompt with LangChain model
    summary_messages = [
        SystemMessage(content=summary_system_prompt),
        HumanMessage(content=last_message.content)
    ]
    
    summary_response = model.invoke(summary_messages)
    summary_text = summary_response.content
    
    # Load existing PPTX or create new
    if os.path.exists(PPTX_PATH):
        prs = Presentation(PPTX_PATH)
    else:
        prs = Presentation()

    # Add a new slide
    slide_layout = prs.slide_layouts[1]
    slide = prs.slides.add_slide(slide_layout)
    slide.shapes.title.text = "--Requirements Summary--"
    slide.placeholders[1].text = summary_text

    # Save PPTX
    prs.save(PPTX_PATH)

    return Command(
        goto=END,
        update={"messages": messages},
    )

# Tool execution node
tool_node = ToolNode(tools)

# Routing
def should_continue(state: AgentState) -> Literal["tools", "summary_agent"]:
    """Route to tools or end based on tool calls"""
    last_message = state["messages"][-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return "summary_agent"

# Build Graph with proper tool routing
workflow = StateGraph(AgentState)
workflow.add_node("agent", call_llm)
workflow.add_node("summary_agent", save_last_llm_to_pptx)
workflow.add_node("tools", tool_node)

workflow.add_edge(START, "agent")
workflow.add_conditional_edges(
    "agent", 
    should_continue, 
    {"tools": "tools", "summary_agent": "summary_agent"}
)
workflow.add_edge("tools", "agent")  # After tools, go back to agent
workflow.add_edge("summary_agent", END)

app = workflow.compile()