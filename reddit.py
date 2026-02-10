import os
import json
import requests
from dotenv import load_dotenv

# load environment variables
load_dotenv()

url = "https://www.reddit.com/r/developersIndia/comments/1nfswni/laid_off_with_6_years_of_experience_how_difficult/.json"
headers = {"User-Agent": os.getenv("USER_AGENT")}

# Fetch from Reddit API
data = requests.get(url, headers=headers).json()


def extract_comments(data, depth=0):
    results = []

    for child in data["data"]["children"]:
        kind = child["kind"]
        info = child["data"]

        # Post (kind = t3)
        if kind == "t3":
            if "selftext" in info and info["selftext"]:
                results.append({
                    "type": "post",
                    "body": info["selftext"],
                    "ups": info.get("ups", 0),
                    "created_utc": info.get("created_utc", None),
                    "depth": 0
                })

        # Comment (kind = t1)
        elif kind == "t1":
            results.append({
                "type": "comment",
                "body": info.get("body", ""),
                "ups": info.get("ups", 0),
                "created_utc": info.get("created_utc", None),
                "depth": depth
            })

            # Recursively extract replies
            if "replies" in info and info["replies"]:
                results.extend(
                    extract_comments(info["replies"], depth=depth+1)
                )

    return results

comments = data[1]  # the comment section
all_comments = extract_comments(comments)

print(len(all_comments))
print(all_comments[:3])
