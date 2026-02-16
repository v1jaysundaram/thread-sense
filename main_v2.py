# -------------------------------
# thread-sense (v1)
# -------------------------------

# Import Libraries
import requests
from typing import TypedDict, List
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, START, END

# Load environment variables
load_dotenv()  

# Initialize the LLM
llm = ChatOpenAI()


# Define State  
class ThreadState(TypedDict):
    user_query: str
    url: str
    title: str
    description: str
    all_comments: List[str]
    comment_context: str
    insight: str

# ---------------------------------------------
# Helper Function: Extract Comments & Replies
# ----------------------------------------------

def extract_comment_texts(comment_listing):
    """
    Recursively extract all comment bodies into a flat list
    """
    comment_texts = []

    children = comment_listing["data"]["children"]

    for item in children:
        if item["kind"] == "t1":
            comment_info = item["data"]

            body_text = comment_info.get("body", "")
            if body_text:
                comment_texts.append(body_text)

            replies = comment_info.get("replies")
            if replies and isinstance(replies, dict):
                comment_texts.extend(
                    extract_comment_texts(replies)
                )

    return comment_texts

# -------------------------------
# Prompt Template (Analyze)
# -------------------------------
analyze_prompt = ChatPromptTemplate.from_template(
    """
You are analyzing a Reddit thread.
Provide a concise, structured answer addressing the user question.

Title:
{title}

Description:
{description}

Comments:
{comments}

User Question:
{user_query}
"""
)


# -------------------------------
# Node 1: Extract  + Summarize
# -------------------------------
def analyze_thread(state: ThreadState) -> ThreadState:

    url = state["url"]

    headers = {"User-Agent": "thread-sense-app/0.1 (by u/vijai_sundaram)"}
    reddit_response = requests.get(url, headers=headers).json()

    # Extract title and description
    title = reddit_response[0]["data"]["children"][0]["data"]["title"]
    description = reddit_response[0]["data"]["children"][0]["data"]["selftext"]

    # Extract comments
    comments_block = reddit_response[1]
    all_comments = extract_comment_texts(comments_block)
    comment_context = "\n\n".join(all_comments)

    # Format prompt
    formatted_prompt = analyze_prompt.format_messages(
        title=title,
        description=description,
        comments=comment_context,
        user_query=state["user_query"],
    )

    # LLM call
    response = llm.invoke(formatted_prompt)

    return {
        "title": title,
        "description": description,
        "all_comments": all_comments,
        "comment_context": comment_context,
        "insight": response.content
    }


# -------------------------------
# Build Graph
# -------------------------------
graph_builder = StateGraph(ThreadState)

graph_builder.add_node("analyze_thread", analyze_thread)

graph_builder.add_edge(START, "analyze_thread")
graph_builder.add_edge("analyze_thread", END)

graph = graph_builder.compile()


# -------------------------------
# Test the workflow
# -------------------------------

url = "https://www.reddit.com/r/startups/comments/1qi1f94/salary_range_for_preseed_founders_that_just/.json"
user_query = "What is average salary range for pre-seed founders that just raised their round?"

# Initial state
initial_state = {
        "user_query": user_query,
        "url": url,
        "title": "",
        "description": "",
        "all_comments": [],
        "comment_context": "",
        "insight": "",
    }

# Run the full workflow
final_state = graph.invoke(initial_state)

print(final_state["insight"])

