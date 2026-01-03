from __future__ import annotations
from typing import Annotated, TypedDict, List
from uuid import uuid4
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.types import Command
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

# agents 
from agents.Functional_Requirements import app as Functional_Requirements
from agents.Introduction import app as Introduction
from agents.Compliance import app as Compliance
# from agents.PPTX import app as PPTXs
load_dotenv()

# --------- State ---------
class State(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    current_stage: str
    completed_stages: List[str]
    session_id: str


# --------- Agent wrappers ---------

def run_Introduction(state: State) -> State:
    out = Introduction.invoke({"messages": state["messages"]})
    msgs = out.get("messages", [])
    return {"messages": msgs}

def run_Functional_Requirements(state: State) -> State:
    # Call your agent app with current messages
    out = Functional_Requirements.invoke({"messages": state["messages"]})
    # Expect out to contain {"messages": [...]}
    msgs = out.get("messages", [])
    return {"messages": msgs}


def run_Compliance(state: State) -> State:
    out = Compliance.invoke({"messages": state["messages"]})
    msgs = out.get("messages", [])
    return {"messages": msgs}

# def run_PPTXs(state: State) -> State:
#     out = PPTXs.invoke({"messages": state["messages"]})
#     msgs = out.get("messages", [])
#     return {"messages": msgs}    


# --------- Human-in-the-loop (CLI) ---------
def hil_node(state: State) -> Command:
    """
    Simple interactive approval step in the terminal.
    Shows the last AI message and asks: approve or revise?
    If revise: ask for feedback and route back to the same stage with feedback appended.
    If approve: mark current stage completed and go back to supervisor.
    """
    current = state.get("current_stage", "")
    session = state.get("session_id", "unknown")

    # Grab last AI content to show to human
    last_ai = None
    for msg in reversed(state["messages"]):
        if isinstance(msg, AIMessage):
            last_ai = msg
            break

    print("\n" + "=" * 70)
    print(f"HUMAN REVIEW (Session: {session}, Stage: {current})")
    if last_ai and last_ai.content:
        print("\n--- Agent Output (last AI message) ---")
        print(last_ai.content if isinstance(last_ai.content, str) else str(last_ai.content))
    else:
        print("\n(No AI message found; showing full messages length =", len(state["messages"]), ")")

    choice = input("\nApprove this stage? [y = approve / n = revise]: ").strip().lower()
    if choice == "y":
        # Mark stage completed and return to supervisor
        completed = list(state.get("completed_stages", []))
        if current and current not in completed:
            completed.append(current)
        print(f" Approved: {current} (Session: {session})")
        return Command(
            goto="supervisor",
            update={"completed_stages": completed}
        )
    else:
        # Collect feedback then go back to the same agent
        feedback = input("Type your feedback (it will be appended as HumanMessage): ").strip()
        new_msgs = state["messages"] + [HumanMessage(content=f"[Reviewer Feedback for {current}]: {feedback}")]
        print(f" Re-running {current} with your feedback attached...")
        return Command(
            goto=current,   # back to the same agent
            update={"messages": new_msgs}
        )


# --------- Supervisor ---------
def supervisor_node(state: State) -> Command:
    """
    Decides which agent to call next.
    Order: Introduction -> Functional_Requirements -> Compliance
    Uses LLM suggestion; falls back to the next remaining in sequence.
    """
    session_id = state.get("session_id", "unknown")
    completed = state.get("completed_stages", [])
    all_stages = ["Introduction", "Functional_Requirements", "Compliance"]

    # If already done: end
    if len(completed) >= len(all_stages):
        print(f" All stages completed! (Session: {session_id})")
        return Command(goto=END)

    # Available / remaining stages
    remaining = [s for s in all_stages if s not in completed]

    # Ask LLM to pick, but we'll validate & fallback
    model = init_chat_model("openai:gpt-5-mini")
    prompt = f"""
You are a workflow supervisor (session {session_id}).
Completed: {completed}
Remaining: {remaining}
Pick the next stage from remaining ONLY. Respond with one token: {remaining}.
"""
    response = model.invoke([
        SystemMessage(content="You respond with only one of the remaining stage names. No extra words."),
        HumanMessage(content=prompt.strip())
    ])
    decision = (response.content or "").strip()

    if decision not in remaining:
        # Fallback to next in sequence
        decision = remaining[0]

    print(f" Supervisor selected: {decision} (Session: {session_id})")

    # Set current_stage and move to that node
    decision_msg = SystemMessage(
        content=f"Supervisor decided to call {decision}. Completed: {completed}. Session: {session_id}"
    )
    return Command(
        goto=decision,
        update={
            "messages": state["messages"] + [decision_msg],
            "current_stage": decision
        }
    )


# --------- Build Graph ---------
def build_graph():
    g = StateGraph(State)

    # Nodes
    g.add_node("supervisor", supervisor_node)
    g.add_node("Introduction", run_Introduction)
    g.add_node("Functional_Requirements", run_Functional_Requirements)
    g.add_node("Compliance", run_Compliance)
    # g.add_node("PPTXs", run_PPTXs)
    g.add_node("HIL", hil_node)

    # Edges
    g.add_edge(START, "supervisor")
    # After each agent, go to HIL (approval). HIL will either loop back to same agent (revise) or go to supervisor (approve).
    g.add_edge("Introduction", "HIL")
    g.add_edge("Functional_Requirements", "HIL")
    g.add_edge("Compliance", "HIL")
    # g.add_edge("PPTXs", "HIL")

    # End condition handled by supervisor when all complete
    return g.compile()


app = build_graph()


# --------- CLI Runner (Interactive) ---------
def _print_header():
    print("\n" + "#" * 70)
    print("# Interactive Supervisor Workflow")
    print("# Type your initial goal/request; then approve or revise each stage.")
    print("#" * 70 + "\n")


def main():
    _print_header()
    session_id = str(uuid4())
    user_goal = input("Describe your goal / topic: ").strip()
    if not user_goal:
        user_goal = "Create a comprehensive article on healthy budgeting and wellness."

    # Initial state
    state: State = {
        "messages": [HumanMessage(content=user_goal)],
        "current_stage": "",
        "completed_stages": [],
        "session_id": session_id
    }

    # Run until END
    # We simply loop calling app.invoke with the evolving state; HIL node handles approval.
    while True:
        result = app.invoke(state)
        state.update(result)

        # Check end condition (supervisor will END when 3/3 done)
        if len(state.get("completed_stages", [])) >= 3:
            print("\n Workflow finished! Stages completed:", state["completed_stages"])
            
            doc = Document('demoF1.docx')

            # Process all paragraphs in tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for paragraph in cell.paragraphs:
                            # Set alignment to right
                            paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

            # Process all paragraphs outside tables
            for paragraph in doc.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

            # Save the document
            doc.save('demoF_rtl.docx')
            

            print("Done! All text should now be right-aligned")
            
            # Print final AI output (last AI message)
            last_ai = None
            for msg in reversed(state["messages"]):
                if isinstance(msg, AIMessage):
                    last_ai = msg
                    break
            if last_ai:
                print("\n--- FINAL OUTPUT (last AI message) ---")
                print(last_ai.content if isinstance(last_ai.content, str) else str(last_ai.content))
            break


if __name__ == "__main__":
    main()