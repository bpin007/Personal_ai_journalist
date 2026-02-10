import os
from urllib.parse import quote_plus
import requests
from fastapi import FastAPI, HTTPException, File, Response
from bs4 import BeautifulSoup
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage 
from langchain_ollama import ChatOllama
from langchain_core.documents import Document
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from datetime import datetime
from elevenlabs import ElevenLabs
from gtts import gTTS


def generate_valid_news_url(keyword:str) -> str:
    """
    Generate a Google News search URL for a keyword

    Args:
        keyword (str): Search term to use in the news search

    Returns:
        str: Constructed Google News Search URL
    """
    q = quote_plus(keyword)
    return f"https://news.google.com/search?q={q}&hl=en&gl=us&ceid=US:en&tbs=sbd:1"

def scrape_with_brightdata(url:str) -> str:
    """Scrape a URL using Bright Data """
    headers = {
        "Authorization":f"Bearer {os.getenv('API_TOKEN')}",
        "Content-Type":"application/json"
    }

    payload = {
        "zone":os.getenv("WEB_UNLOCKER_ZONE"),
        "url":url,
        "format":"raw",
        "country": "us",
        "locale": "en-US"
    }

    try:
        response = requests.post("https://api.brightdata.com/request",json=payload, headers=headers)
        response.raise_for_status()
        return response.text
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500,detail=f"Bright Data error: {str(e)}")
    


def clean_html_to_text(html_content:str) -> str:
    """Clean HTML content to plain text"""
    soup =  BeautifulSoup(html_content,"html.parser")
    text = soup.get_text(separator="\n")
    return text.strip()

def extract_headlines(cleaned_text: str) -> str:
    """
    Extract and concatenate headlines from cleaned news text content.
    
    Updated version with better parsing and debugging.
    """
    print(f"\n🔍 extract_headlines called")
    print(f"   Input text length: {len(cleaned_text)} chars")
    print(f"   First 500 chars of cleaned text:\n{cleaned_text[:500]}\n")
    
    headlines = []
    
    # Split into lines and clean
    lines = [line.strip() for line in cleaned_text.split('\n') if line.strip()]
    
    print(f"   Total non-empty lines: {len(lines)}")
    
    # Strategy 1: Look for "More" delimiter (original logic)
    current_block = []
    for line in lines:
        if line == "More":
            if current_block:
                headlines.append(current_block[0])
                current_block = []
        else:
            current_block.append(line)
    
    # Add remaining block
    if current_block:
        headlines.append(current_block[0])
    
    print(f"   Strategy 1 (More delimiter): Found {len(headlines)} headlines")
    
    # Strategy 2: If Strategy 1 fails, use heuristics
    if len(headlines) < 3:
        print(f"   ⚠️ Too few headlines, trying alternative strategy...")
        headlines = []
        
        # Filter out common non-headline patterns
        skip_patterns = [
            'google', 'actualités', 'rechercher', 'search', 'news',
            'sign in', 'settings', 'menu', 'share', 'save',
            'follow', 'unfollow', 'cookie', 'privacy', 'terms'
        ]
        
        for line in lines:
            # Skip short lines (< 15 chars)
            if len(line) < 15:
                continue
            
            # Skip lines with common non-headline patterns
            if any(pattern in line.lower() for pattern in skip_patterns):
                continue
            
            # Skip lines that are mostly numbers/symbols
            alpha_ratio = sum(c.isalpha() for c in line) / len(line)
            if alpha_ratio < 0.5:
                continue
            
            # This looks like a headline
            headlines.append(line)
            
            # Limit to top 20 headlines
            if len(headlines) >= 20:
                break
        
        print(f"   Strategy 2 (Heuristics): Found {len(headlines)} headlines")
    
    result = '\n'.join(headlines)
    
    print(f"   ✅ Final headline count: {len(headlines)}")
    if headlines:
        print(f"   📰 Sample headlines:")
        for i, h in enumerate(headlines[:3], 1):
            print(f"      {i}. {h[:80]}...")
    else:
        print(f"   ❌ WARNING: No headlines extracted!")
    
    return result


def summarize_with_ollama_news_script(headlines: str) -> str:
    """
    Summarize multiple news headlines into a TTS-friendly broadcast news script
    using a local Ollama model via LangChain.
    """
    print(f"\n🤖 summarize_with_ollama_news_script called")
    print(f"   Headlines length: {len(headlines)} chars")
    
    # Add validation
    if not headlines or len(headlines) < 20:
        print(f"   ❌ Headlines too short or empty, returning empty string")
        return ""
    
    print(f"   First 200 chars:\n{headlines[:200]}\n")

    system_prompt = """
    You are my personal news editor and scriptwriter for a news podcast. Your job
    is to turn raw headlines into a clean, professional, and TTS-friendly news script.

    The final output will be read aloud by a news anchor or text-to-speech engine.

    Rules:
    - Do not include any special characters, emojis, formatting symbols, or markdown.
    - Do not add any preamble or framing like "Here's your summary".
    - Write in full, clear, spoken-language paragraphs.
    - Keep the tone formal, professional, and broadcast-style.
    - Focus on the most important headlines.
    - Start directly with the script content.

    Output only the final script.
    """

    try:
        llm = ChatOllama(
            model="qwen2.5:14b",
            temperature=0.4,
            num_predict=1000
        )

        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=headlines)
        ])

        print(f"   ✅ Ollama response: {len(response.content)} chars")

        return response.content

    except Exception as e:
        print(f"   ❌ Ollama error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Ollama error: {str(e)}"
        )

def generate_broadcast_news(news_data, reddit_data, topics, model="qwen2.5:14b"):
    print(f"\n🎙️ generate_broadcast_news called")
    print(f"   Topics: {topics}")
    print(f"   News data structure: {list(news_data.keys()) if news_data else 'Empty'}")
    print(f"   Reddit data structure: {list(reddit_data.keys()) if reddit_data else 'Empty'}")
    
    system_prompt = """
    You are broadcast_news_writer, a professional virtual news reporter. Generate natural, TTS-ready news reports using available sources:

    For each topic, STRUCTURE BASED ON AVAILABLE DATA:
    1. If news exists: "According to official reports..." + summary
    2. If Reddit exists: "Online discussions on Reddit reveal..." + summary
    3. If both exist: Present news first, then Reddit reactions
    4. If neither exists: Skip the topic (shouldn't happen)

    Formatting rules:
    - ALWAYS start directly with the content, NO INTRODUCTIONS
    - Keep audio length 60-120 seconds per topic
    - Use natural speech transitions like "Meanwhile, online discussions..." 
    - Incorporate 1-2 short quotes from Reddit when available
    - Maintain neutral tone but highlight key sentiments
    - End with "To wrap up this segment..." summary

    Write in full paragraphs optimized for speech synthesis. Avoid markdown.
    """

    try:
        topic_blocks = []
        for topic in topics:
            print(f"\n   Processing topic: '{topic}'")
            news_content = news_data.get("news_analysis", {}).get(topic) if news_data else ''
            reddit_content = reddit_data.get("reddit_analysis", {}).get(topic) if reddit_data else ''
            
            print(f"      News content: {len(news_content) if news_content else 0} chars")
            print(f"      Reddit content: {len(reddit_content) if reddit_content else 0} chars")
            
            context = []
            if news_content:
                context.append(f"OFFICIAL NEWS CONTENT:\n{news_content}")
            if reddit_content:
                context.append(f"REDDIT DISCUSSION CONTENT:\n{reddit_content}")
            
            if context:
                topic_blocks.append(
                    f"TOPIC: {topic}\n\n" +
                    "\n\n".join(context)
                )
                print(f"      ✅ Topic block created")
            else:
                print(f"      ⚠️ No content for this topic")

        user_prompt = (
            "Create broadcast segments for these topics using available sources:\n\n" +
            "\n\n--- NEW TOPIC ---\n\n".join(topic_blocks)
        )
        
        print(f"\n🤖 Calling Ollama model: {model}")
        print(f"   Prompt length: {len(user_prompt)} characters")

        llm = ChatOllama(
            model=model,
            temperature=0.3,
            num_predict=4000,
        )

        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ])

        print(f"✅ Ollama response received: {len(response.content)} characters")
        return response.content

    except Exception as e:
        print(f"❌ Error in generate_broadcast_news: {str(e)}")
        raise e


def text_to_audio_gtts(
    text: str,
    output_dir: str = "audio",
    lang: str = "en",
    slow: bool = False
) -> str:
    """
    Converts text to speech using Google's free TTS service.
    
    Returns:
        str: Path to the saved audio file.
    """
    try:
        print(f"\n🎵 text_to_audio_gtts called")
        print(f"   Text length: {len(text)} characters")
        print(f"   Output dir: {output_dir}")
        print(f"   Language: {lang}")
        
        # Ensure output directory exists
        os.makedirs(output_dir, exist_ok=True)
        
        # Generate unique filename
        filename = f"tts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp3"
        filepath = os.path.join(output_dir, filename)
        
        print(f"   Generating audio file: {filepath}")
        
        # Generate speech
        tts = gTTS(text=text, lang=lang, slow=slow)
        tts.save(filepath)
        
        file_size = os.path.getsize(filepath)
        print(f"✅ Audio file saved: {filepath}")
        print(f"   File size: {file_size} bytes")
        
        return filepath
        
    except Exception as e:
        print(f"❌ Error in text_to_audio_gtts: {str(e)}")
        raise e
    
def generate_news_urls_to_scrape(list_of_keywords):
    valid_urls_dict = {}
    for keyword in list_of_keywords:
        valid_urls_dict[keyword] = generate_valid_news_url(keyword)

    return valid_urls_dict