from utils import *
from aiolimiter import AsyncLimiter
from dotenv import load_dotenv
from typing import Dict, List
import asyncio

load_dotenv()

class NewsScapper:
    _rate_limiter = AsyncLimiter(5, 1)

    async def scrape_news(self, topics: List[str]) -> Dict[str, str]:
        """Scrape and analyze news articles"""
        print(f"\n📰 NewsScapper.scrape_news called with topics: {topics}")
        results = {}

        for i, topic in enumerate(topics, 1):
            print(f"\n{'='*50}")
            print(f"📌 Processing topic {i}/{len(topics)}: '{topic}'")
            print(f"{'='*50}")
            
            async with self._rate_limiter:
                try:
                    # Generate URL
                    urls = generate_news_urls_to_scrape([topic])
                    print(f"🔗 Generated URL: {urls[topic]}")
                    
                    # Scrape
                    print(f"🌐 Scraping with BrightData...")
                    search_html = scrape_with_brightdata(urls[topic])
                    print(f"✅ HTML scraped: {len(search_html)} characters")
                    
                    # Clean
                    print(f"🧹 Cleaning HTML...")
                    clean_text = clean_html_to_text(search_html)
                    print(f"✅ Cleaned text: {len(clean_text)} characters")
                    
                    # Extract headlines
                    print(f"📰 Extracting headlines...")
                    headlines = extract_headlines(clean_text)
                    headline_count = len(headlines.split('\n'))
                    print(f"✅ Extracted {headline_count} headlines")
                    print(f"📄 First 150 chars of headlines:\n{headlines[:150]}...")
                    
                    # Summarize
                    print(f"🤖 Summarizing with Ollama...")
                    summary = summarize_with_ollama_news_script(headlines=headlines)
                    print(f"✅ Summary generated: {len(summary)} characters")
                    print(f"📝 First 150 chars of summary:\n{summary[:150]}...")
                    
                    results[topic] = summary
                    print(f"✅ Topic '{topic}' completed successfully")
                    
                except Exception as e:
                    error_msg = f"Error: {str(e)}"
                    print(f"❌ Error for topic '{topic}': {error_msg}")
                    results[topic] = error_msg
                    
                await asyncio.sleep(1)
                print(f"⏱️ Rate limit cooldown (1 second)")

        print(f"\n{'='*50}")
        print(f"✅ ALL TOPICS PROCESSED")
        print(f"📊 Results summary: {list(results.keys())}")
        print(f"{'='*50}\n")
        
        return {"news_analysis": results}