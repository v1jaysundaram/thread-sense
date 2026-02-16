# -------------------------------
# thread-sense (v1)
# -------------------------------

# Import Libraries
import requests
from typing import TypedDict, List, Dict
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
    filtered_comments: List[Dict] 
    comment_context: str
    insight: str

# ---------------------------------------------
# Helper Function: Normalize Reddit URL
# ----------------------------------------------

def normalize_reddit_url(url: str) -> str:
    """
    Ensure the URL ends with /.json
    """
    # Remove existing .json if user already included it
    if url.endswith(".json"):
        return url

    # Ensure trailing slash
    if not url.endswith("/"):
        url = url + "/"

    # Append .json
    return url + ".json"

# ---------------------------------------------
# Helper Function: Extract Comments + Upvotes
# ----------------------------------------------

def extract_comment_data(comment_listing):
    """
    Recursively extract comment bodies with upvotes
    """
    extracted = []

    children = comment_listing["data"]["children"]

    for item in children:
        if item["kind"] == "t1":
            data = item["data"]

            body = data.get("body", "")
            score = data.get("score", 0)

            if body:
                extracted.append({
                    "text": body,
                    "score": score
                })

            replies = data.get("replies")
            if replies and isinstance(replies, dict):
                extracted.extend(extract_comment_data(replies))

    return extracted

# -------------------------------
# Prompt Template (Analyze)
# -------------------------------
analyze_prompt = ChatPromptTemplate.from_template(
    """
You are analyzing a Reddit discussion thread.

Answer the user question using insights from the thread.
If there is not enough information, say you do not know.

Adapt your response to the complexity of the question and discussion:

- If the question is straightforward, provide a clear and concise answer (2-4 lines). Do not add unnecessary sections.
- If the discussion is nuanced, contains multiple viewpoints, or requires deeper analysis, you may structure your response using relevant sections such as:

  Brief Overview  
  Key Insights  
  Important Perspectives  
  Actionable Takeaway or Conclusion  

Only include sections that are genuinely useful for answering the question.  
Do not force a template. Avoid unnecessary formatting.
Be concise, direct, and insight-focused.

Title:
{title}

Description:
{description}

Filtered Comments (Top Ranked by Upvotes):
{comments}

User Question:
{user_query}
"""
)

# -------------------------------
# Node 1: Extraction + Filtering
# -------------------------------
def extract_thread_data(state: ThreadState) -> ThreadState:

    #Normalize URL
    url = normalize_reddit_url(state["url"])

    headers = {"User-Agent": "thread-sense-app/0.1 (by u/vijai_sundaram)"}
    reddit_response = requests.get(url, headers=headers).json()

    # Extract title and description
    title = reddit_response[0]["data"]["children"][0]["data"]["title"]
    description = reddit_response[0]["data"]["children"][0]["data"]["selftext"]

    # Extract comments with scores
    comments_block = reddit_response[1]
    extracted_comments = extract_comment_data(comments_block)

    # Sort by upvotes descending
    sorted_comments = sorted(
        extracted_comments,
        key=lambda x: x["score"],
        reverse=True
    )

    # Keep top 50%
    top_half_count = max(1, len(sorted_comments) // 2)
    filtered_comments = sorted_comments[:top_half_count]

    # Keep only text for LLM
    filtered_texts = [c["text"] for c in filtered_comments]

    comment_context = "\n\n".join(filtered_texts)

    return {
        "title": title,
        "description": description,
        "all_comments": sorted_comments,
        "filtered_comments": filtered_comments,
        "comment_context": comment_context
    }


# -------------------------------
# Node 2: Analyze
# -------------------------------
def analyze_thread(state: ThreadState) -> ThreadState:

    formatted_prompt = analyze_prompt.format_messages(
        title=state["title"],
        description=state["description"],
        comments=state["comment_context"],
        user_query=state["user_query"],
    )

    response = llm.invoke(formatted_prompt)

    return {
        "insight": response.content
    }


# -------------------------------
# Build Graph
# -------------------------------
graph_builder = StateGraph(ThreadState)

graph_builder.add_node("extract_thread_data", extract_thread_data)
graph_builder.add_node("analyze_thread", analyze_thread)

graph_builder.add_edge(START, "extract_thread_data")
graph_builder.add_edge("extract_thread_data", "analyze_thread")
graph_builder.add_edge("analyze_thread", END)

graph = graph_builder.compile()


# -------------------------------
# Test the workflow
# -------------------------------

url = "https://www.reddit.com/r/startups/comments/1qi1f94/salary_range_for_preseed_founders_that_just"
user_query = "What is average salary range for pre-seed founders that just raised their round?"

# Initial state
initial_state = {
        "user_query": user_query,
        "url": url,
        "title": "",
        "description": "",
        "all_comments": [],
        "filtered_comments": [],
        "joined_comments": "",
        "insight": "",
    }

# Run the full workflow
final_state = graph.invoke(initial_state)

print(final_state["insight"])

