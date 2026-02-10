from fastapi import FastAPI, HTTPException, File, Response
from dotenv import load_dotenv

from models import NewsRequest

# from news_scapper import NewsScapper
from news_scapper_rss import NewsScapper
from reddit_scrapper import scrape_reddit_topics

from utils import *

app = FastAPI()
load_dotenv()

@app.post("/generate-news-audio")
async def generate_news_audio(request: NewsRequest):
    try:
        print("\n" + "="*60)
        print("🎯 NEW REQUEST RECEIVED")
        print("="*60)
        print(f"📋 Source Type: {request.source_type}")
        print(f"📋 Topics: {request.topics}")
        print("="*60 + "\n")
        
        results = {}

        if request.source_type in ["news", "both"]:
            print("📰 Starting NEWS scraping...")
            news_scrapper = NewsScapper()
            results["news"] = await news_scrapper.scrape_news(request.topics)
            print(f"✅ News scraping complete. Results: {list(results['news'].keys())}")
            print(f"📊 News data structure: {results['news']}\n")

        # if request.source_type in ["reddit", "both"]:
        #     print("🔴 Starting REDDIT scraping...")
        #     results["reddit"] = await scrape_reddit_topics(request.topics)
        #     print(f"✅ Reddit scraping complete\n")

        news_data = results.get("news", {})
        reddit_data = results.get("reddit", {})

        print("="*60)
        print("🤖 GENERATING BROADCAST NEWS SCRIPT")
        print("="*60)
        print(f"📄 News data keys: {list(news_data.keys())}")
        print(f"📄 Reddit data keys: {list(reddit_data.keys())}")
        
        # setup LLM Summarizer
        news_summary = generate_broadcast_news(
            news_data=news_data,
            reddit_data=reddit_data,
            topics=request.topics)

        print(f"\n✅ Script generated!")
        print(f"📝 Script length: {len(news_summary)} characters")
        print(f"📝 First 200 chars: {news_summary[:200]}...")
        print("="*60 + "\n")

        # convert summary to audio
        print("🎵 Converting text to audio...")
        audio_path = text_to_audio_gtts(
            text=news_summary,
            output_dir="audio"
        )

        if not audio_path:
            raise HTTPException(status_code=500, detail="Failed to generate audio file")

        print(f"✅ Audio file created: {audio_path}")
        
        with open(audio_path, "rb") as f:
            audio_bytes = f.read()

        print(f"📦 Audio file size: {len(audio_bytes)} bytes")
        print("="*60)
        print("✅ REQUEST COMPLETED SUCCESSFULLY")
        print("="*60 + "\n")

        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={"Content-Disposition": "attachment; filename=news-summary.mp3"}
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # Print the full error to console
        import traceback
        print("\n" + "="*60)
        print("❌ ERROR OCCURRED:")
        print("="*60)
        print(str(e))
        print("="*60)
        traceback.print_exc()
        print("="*60 + "\n")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(
        "backend:app",
        host="0.0.0.0",
        port=1234,
        reload=True
    )