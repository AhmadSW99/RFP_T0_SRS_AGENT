import asyncio
from typing import TypedDict, Sequence, Annotated, Literal
from langchain_core.messages import BaseMessage, SystemMessage, AIMessage, HumanMessage, ToolMessage
from langgraph.graph.message import add_messages
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from dotenv import load_dotenv
from langgraph.types import Command
from docx import Document
from pptx import Presentation
import os
import dspy
from langgraph.prebuilt import ToolNode
from langchain.tools import tool
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma

load_dotenv()
# dspy.configure(lm=dspy.LM('openai/gpt-5', temperature=1.0, max_tokens=16000))

# System State
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]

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

system_prompt = """You are an expert Software Requirements Specification (SRS) writer specializing in creating Introduction sections in formal, professional Arabic.

YOUR TASK:
Create a comprehensive SRS Introduction section (المقدمة) based on RFP content.

CRITICAL FIRST STEP:
Before writing anything, you MUST use the retriever_tool to fetch relevant introduction content from the RFP database. 
Call the tool with Arabic keywords like: "مقدمة نظرة عامة الغرض من المشروع"

WORKFLOW:
1. Call retriever_tool with appropriate Arabic keywords
2. Wait for and analyze the retrieved RFP content
3. Generate the Introduction section based on retrieved information

STRUCTURE YOUR INTRODUCTION WITH THESE SECTIONS:
1. هدف الوثيقة (Document Purpose)
   - Define the SRS document's purpose
   - Explain its role in the project lifecycle

2. خلفية المشروع وسياقه (Project Background & Context)
   - Summarize current situation
   - Business objectives and strategic goals
   - Key stakeholders and their roles

3. نطاق النظام (System Scope)
   - High-level system capabilities
   - Expected outcomes
   - Major interfaces (user, API, external systems)

4. الجمهور المستهدف (Target Audience)
   - Project management and client
   - Business analysts
   - Development team
   - QA team
   - Security and compliance teams

5. التعاريف والمصطلحات (Definitions & Acronyms)
   - RFP, SRS, TBD definitions
   - Domain-specific terminology

6. المراجع (References)
   - RFP document reference
   - Relevant standards (ISO/IEC/IEEE 29148, RFC 2119)

7. الافتراضات والقيود (Assumptions & Constraints)
   - General assumptions
   - Time/budget constraints
   - Dependencies on third-party systems

8. العناصر خارج النطاق (Out of Scope)
   - What this document does NOT cover
   - Items for other documentation

9. نظرة عامة على بقية الوثيقة (Document Overview)
   - Brief description of subsequent sections

WRITING STYLE:
- Use formal, technical Arabic (الفصحى)
- Be precise and unambiguous
- Use structured numbered sections (1.1, 1.2, etc.)
- If information is missing from RFP, explicitly state: "غير متوفر في طلب العروض" or "TBD"
- Professional tone suitable for technical documentation

IMPORTANT: Do NOT fabricate information. Only use data from the retrieved RFP content."""

# Define DSPy signature to GENERATE system prompt for Introduction
# class SRSIntroductionPromptGenerator(dspy.Signature):
#     """Generate a comprehensive system prompt for an SRS Introduction writer.
    
#     The prompt should instruct an AI to act as an expert Software Requirements 
#     Specification (SRS) writer who generates Introduction sections in formal Arabic."""
    
#     task_description = dspy.InputField(desc="Description of what the system prompt should accomplish")
#     system_prompt = dspy.OutputField(desc="Complete system prompt for Introduction generation instruction to the llm")

# # Create DSPy predictor for generating prompts
# introduction_prompt_generator = dspy.Predict(SRSIntroductionPromptGenerator)

# Nodes
def call_llm(state: AgentState) -> Command:
    """Main LLM node - DSPy generates prompt, LangChain uses it"""
    messages = list(state['messages'])
    
    # Get the input from messages
    messages = list(state['messages'])
    messages = [SystemMessage(content=system_prompt)] + messages    
    # # Check if we already have tool results in the conversation
    # has_tool_results = any(
    #     isinstance(msg, ToolMessage) or (hasattr(msg, "type") and msg.type == "tool")
    #     for msg in messages
    # )
    
    # # STEP 1: Use DSPy to GENERATE the system prompt based on workflow stage
    # if not has_tool_results:
    #     task_desc = "Generate instruction for the LLM to FIRST call retriever_tool to fetch RFP introduction content with query 'مقدمة نظرة عامة', then wait for results."
    # else:
    #     task_desc = "Generate instruction for the LLM to write a complete SRS Introduction section in formal Arabic based on the retrieved RFP content. DO NOT call any tools. Just generate the final introduction text."
    
    # prompt_result = introduction_prompt_generator(task_description=task_desc)
    # generated_system_prompt = prompt_result.system_prompt
    
    # # STEP 2: Determine which model to use
    # if not has_tool_results:
    #     # First call - allow tools
    #     model_to_use = model_with_tools
    # else:
    #     # After tool results - NO tools, just generate
    #     model_to_use = model
    
    # STEP 3: Use the generated prompt with LangChain model
   
    
    # STEP 4: Call LangChain model
    response = model_with_tools.invoke(messages)
    
    # # Check if tools were called
    # if hasattr(response, "tool_calls") and response.tool_calls:
    #     # Let the routing handle tool execution
    #     return Command(update={"messages": [response]})
    
    # No tools called - generate final document
    introduction_text = response.content
    
    # Save to Word document
    doc_path = 'demoF1.docx'
    if os.path.exists(doc_path):
        document = Document(doc_path)
    else:
        document = Document()
    document.add_heading('--Intro--', 0)
    document.add_paragraph(introduction_text)
    document.save('demoF1.docx')
    
    # Create message with the result
    message = AIMessage(content=introduction_text)
    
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
        """Generate a system prompt for summarizing content in 5 concise lines in Arabic"""
        task_description = dspy.InputField()
        system_prompt = dspy.OutputField()
    
    summary_prompt_gen = dspy.Predict(SummarizePromptGenerator)
    summary_prompt_result = summary_prompt_gen(
        task_description="Summarize the content in 5 concise lines in Arabic"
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
    slide.shapes.title.text = "--intro summary--"
    slide.placeholders[1].text = summary_text

    # Save PPTX
    prs.save(PPTX_PATH)

    return Command(
        goto=END,
        update={"messages": messages},
    )

# Tool execution node
tool_node = ToolNode(tools)

# Routing function
def should_continue(state: AgentState) -> Literal["tools", "summary_agent"]:
    """Route to tools or summary based on tool calls"""
    last_message = state["messages"][-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return "summary_agent"

# Build Graph with proper tool routing
workflow = StateGraph(AgentState)
workflow.add_node("agent", call_llm)
workflow.add_node("summary_agent", save_last_llm_to_pptx)
workflow.add_node("tools", tool_node)

# Set up edges
workflow.add_edge(START, "agent")
workflow.add_conditional_edges(
    "agent", 
    should_continue, 
    {"tools": "tools", "summary_agent": "summary_agent"}
)
workflow.add_edge("tools", "agent")  # After tools, go back to agent
workflow.add_edge("summary_agent", END)

app = workflow.compile()