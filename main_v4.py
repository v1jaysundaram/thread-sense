# -------------------------------
# thread-sense (v4)
# -------------------------------

# Import Libraries
import requests
import json
from typing import TypedDict, List, Dict
from dotenv import load_dotenv
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import StateGraph, START, END

# Load environment variables
load_dotenv()  

# Initialize the LLM
llm = ChatOpenAI(model="gpt-4o-mini") 

# -------------------------------
# Define State
# -------------------------------
class ThreadState(TypedDict):
    user_query: str
    url: str
    subreddit: str
    title: str
    description: str
    comment_count: int
    all_comments: List[Dict]
    filtered_comments: List[Dict]
    comment_context: str
    thread_type: str
    primary_source: str
    insight: str

# ---------------------------------------------
# Helper Function: Normalize Reddit URL
# ----------------------------------------------

def normalize_reddit_url(url: str) -> str:
    """
    Ensure the URL ends with /.json
    """
    if url.endswith(".json"):
        return url
    
    if not url.endswith("/"):
        url = url + "/"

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


# ---------------------------------------------
# Node 1: Extraction + Metadata (V4 Expanded)
# ----------------------------------------------
def extract_thread_data(state: ThreadState) -> ThreadState:

    url = normalize_reddit_url(state["url"])
    headers = {"User-Agent": "thread-sense-app/0.1 (by u/vijai_sundaram)"}
    reddit_response = requests.get(url, headers=headers).json()

    post_data = reddit_response[0]["data"]["children"][0]["data"]

    title = post_data["title"]
    description = post_data["selftext"]
    subreddit = post_data["subreddit"]
    comment_count = post_data["num_comments"]

    comments_block = reddit_response[1]
    extracted_comments = extract_comment_data(comments_block)

    sorted_comments = sorted(
        extracted_comments,
        key=lambda x: x["score"],
        reverse=True
    )

    top_half_count = max(1, comment_count // 2)
    filtered_comments = sorted_comments[:top_half_count]

    filtered_texts = [c["text"] for c in filtered_comments]
    comment_context = "\n\n".join(filtered_texts)

    return {
        **state,
        "title": title,
        "description": description,
        "subreddit": subreddit,
        "comment_count": comment_count,
        "all_comments": sorted_comments,
        "filtered_comments": filtered_comments,
        "comment_context": comment_context
    }

# ---------------------------------------------
# Node 2: Archetype Detection 
# ----------------------------------------------

# Prompt Template - Archetype Detection

archetype_prompt = ChatPromptTemplate.from_template(
"""
You are classifying a Reddit thread.

Based on the title, description, subreddit, and number of comments, classify the thread into one of:

- question-led
- experience-led
- balanced

Also determine the primary source of value:
- comments
- post
- both

Return strictly in JSON format:
{{
  "thread_type": "",
  "primary_source": ""
}}

Subreddit: {subreddit}
Title: {title}
Description: {description}
Comment Count: {comment_count}
"""
)

# Node Building - Archetype Detection

class ThreadArchetype(BaseModel):
    thread_type: str
    primary_source: str

archetype_chain = archetype_prompt | llm.with_structured_output(ThreadArchetype)

def detect_archetype(state: ThreadState) -> ThreadState:
    result = archetype_chain.invoke({
        "subreddit": state["subreddit"],
        "title": state["title"],
        "description": state["description"],
        "comment_count": state["comment_count"],
    })
    
    return {
        "thread_type": result.thread_type,
        "primary_source": result.primary_source
    }


# ---------------------------------------------
# Node 3: Analyze
# ----------------------------------------------

# Prompt Template - Analyze

analyze_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
You are an analytical assistant evaluating a Reddit discussion.

Thread Archetype: {thread_type}
Primary Source of Value: {primary_source}

Baseline Reasoning Rules:

1. First, understand the nature of the thread using the archetype.
   - If question-led: identify the strongest supported answers and areas of consensus.
   - If experience-led: extract lessons, insights, and generalizable takeaways.
   - If balanced: identify competing viewpoints and summarize arguments fairly.

2. Use the primary source of value to guide emphasis:
   - comments → prioritize community responses.
   - post → prioritize the original description.
   - both → weigh both sources carefully.

3. Shape the final answer strictly around the user query.
   Do not provide generic summaries unless the query explicitly asks for one.

4. If insufficient information is available, state that clearly.

Be concise, analytical, and structured when necessary.
Avoid unnecessary verbosity.
"""
    ),
    (
        "human",
        """
Reddit Thread Context

Title:
{title}

Description:
{description}

Filtered Comments (Top Ranked by Score):
{comments}

User Question:
{user_query}

Response Guidelines:

- If the question does not have a clear answer in the context, say "I do not know based on the available information."
- If the question is straightforward, respond in 2-4 clear sentences.
- If the discussion is complex or multi-perspective, structure the response using relevant sections such as:

  Brief Overview  
  Key Insights  
  Important Perspectives  
  Actionable Takeaway or Conclusion  

- Only include sections that genuinely improve clarity.
- Do NOT force all sections.
- Prioritize relevance over completeness.
"""
    )
])

# Node Building - Analyze

def analyze_thread(state: ThreadState) -> ThreadState:

    formatted_messages = analyze_prompt.format_messages(
        thread_type=state["thread_type"],
        primary_source=state["primary_source"],
        title=state["title"],
        description=state["description"],
        comments=state["comment_context"],
        user_query=state["user_query"],
    )

    response = llm.invoke(formatted_messages)

    return {
        "insight": response.content
    }

# -------------------------------
# Build Graph (V4)
# -------------------------------
graph_builder = StateGraph(ThreadState)

graph_builder.add_node("extract_thread_data", extract_thread_data)
graph_builder.add_node("detect_archetype", detect_archetype)
graph_builder.add_node("analyze_thread", analyze_thread)

graph_builder.add_edge(START, "extract_thread_data")
graph_builder.add_edge("extract_thread_data", "detect_archetype")
graph_builder.add_edge("detect_archetype", "analyze_thread")
graph_builder.add_edge("analyze_thread", END)

graph = graph_builder.compile()


# -------------------------------
# Test
# -------------------------------

url = "https://www.reddit.com/r/startups/comments/1qi1f94/salary_range_for_preseed_founders_that_just"

user_query = "What is the sentiment of the discussion?"

# Initial state
initial_state = {
        "user_query": user_query,
        "url": url,
        "subreddit": "",
        "title": "",
        "description": "",
        "comment_count": 0,
        "all_comments": [],
        "filtered_comments": [],
        "comment_context": "",
        "thread_type": "",
        "primary_source": "",
        "insight": "",
    }

# Run the full workflow
final_state = graph.invoke(initial_state)

print(final_state["insight"])