import feedparser
from typing import Dict, List
from urllib.parse import quote_plus
from utils import *
from aiolimiter import AsyncLimiter
from dotenv import load_dotenv
from typing import Dict, List
import asyncio

class NewsScapper:
    async def scrape_news(self, topics: List[str]) -> Dict[str, str]:
        """Scrape news using Google News RSS"""
        print(f"\n📰 NewsScapper.scrape_news called with topics: {topics}")
        results = {}

        for i, topic in enumerate(topics, 1):
            print(f"\n{'='*50}")
            print(f"📌 Processing topic {i}/{len(topics)}: '{topic}'")
            print(f"{'='*50}")
            
            try:
                # Generate RSS URL
                rss_url = f"https://news.google.com/rss/search?q={quote_plus(topic)}&hl=en&gl=us&ceid=US:en"
                print(f"🔗 RSS URL: {rss_url}")
                
                # Fetch and parse RSS
                print(f"📡 Fetching RSS feed...")
                feed = feedparser.parse(rss_url)
                
                if not feed.entries:
                    print(f"⚠️ No news found for '{topic}'")
                    results[topic] = f"No recent news found for {topic}"
                    continue
                
                # Extract headlines (top 20)
                headlines = []
                for entry in feed.entries[:20]:
                    # RSS gives you: title, link, published, source
                    headlines.append(entry.title)
                
                headline_text = '\n'.join(headlines)
                print(f"✅ Extracted {len(headlines)} headlines")
                print(f"📄 First headline: {headlines[0][:100]}...")
                
                # Summarize with Ollama
                print(f"🤖 Summarizing with Ollama...")
                summary = summarize_with_ollama_news_script(headlines=headline_text)
                print(f"✅ Summary generated: {len(summary)} characters")
                print(f"📝 First 150 chars: {summary[:150]}...")
                
                results[topic] = summary
                print(f"✅ Topic '{topic}' completed successfully")
                
            except Exception as e:
                error_msg = f"Error: {str(e)}"
                print(f"❌ Error for topic '{topic}': {error_msg}")
                results[topic] = error_msg
            
            await asyncio.sleep(0.5)  # Be nice to Google's servers

        print(f"\n{'='*50}")
        print(f"✅ ALL TOPICS PROCESSED")
        print(f"📊 Results: {list(results.keys())}")
        print(f"{'='*50}\n")
        
        return {"news_analysis": results}