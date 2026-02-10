from typing import List
import os, asyncio
from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools
from langgraph.prebuilt import create_react_agent
from langchain_ollama import ChatOllama
from aiolimiter import AsyncLimiter
from datetime import datetime,timedelta

load_dotenv()

model = ChatOllama(
    model="glm-4.7:cloud",
    temperature=0
)

limiter = AsyncLimiter(1, 5)

server_params = StdioServerParameters(
    command="npx",
    env={
        "API_TOKEN": os.getenv("API_TOKEN"),
        "WEB_UNLOCKER_ZONE": os.getenv("WEB_UNLOCKER_ZONE")
    },
    args=["@brightdata/mcp"]
)

async def scrape_reddit_topics(topics: List[str]) -> dict[str, dict]:
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await load_mcp_tools(session)
            agent = create_react_agent(model, tools)

            reddit_results = {}

            for topic in topics:
                async with limiter:
                    summary = await process_topic(agent, topic)
                    reddit_results[topic] = summary

            return {"reddit_analysis": reddit_results}


mcp_limiter  = AsyncLimiter(1,15)

two_weeks_ago = datetime.today() - timedelta(days=14)
two_weeks_ago_str = two_weeks_ago.strftime('%Y-%m-%d')

async def process_topic(agent, topic:str):
    async with mcp_limiter:
        messages =[
            {
                "role":"System",
                "content":f"""You are Reddit analysis experts. Use available tools to:
                1. Find top 2 posts about the given topic BUT only after {two_weeks_ago_str}, Nothing before this date strictly!
                2. Analyze  their content and sentiment
                3. Create a summary of discussions and overall sentiment 
                """
            },
            {
                "role":"user",
                "content":f"""Analyze Reddit posts about '{topic}'
                Provide a comprehensive summary inculding:
                - Main discussion points
                - Key opinions expressed
                - Any notable trends or patterns
                - Summarize the overall narrative, discussion points and also quote interesting comments without mentioning names
                - Overall sentiment (positive/neutral/negative)
                """
            }
        ]

        try : 
            response = await agent.ainvoke({"messages":messages})
            return response["messages"][-1].content
        except Exception as e:
            raise e