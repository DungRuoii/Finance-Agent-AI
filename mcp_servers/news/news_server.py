import logging
import os
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Dict
import time
import re
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

logger = logging.getLogger(__name__)


class NewsCrawler:
    """Crawler for 2 major Vietnamese financial news sources"""
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
        }
        logger.info("✅ NewsCrawler initialized - 2 sources (CafeF, VnExpress)")

    def search_cafef(self, keyword: str, max_results: int = 8) -> List[Dict]:
        """CafeF.vn - Tag page"""
        try:
            keyword_clean = keyword.split()[0].lower()
            url = f"https://cafef.vn/{keyword_clean}.html"

            response = requests.get(url, headers=self.headers, timeout=15)
            soup = BeautifulSoup(response.content, 'html.parser')

            articles = []
            items = soup.find_all(['h3', 'h2'], limit=max_results * 2)

            for item in items:
                try:
                    link_tag = item.find('a')
                    if not link_tag or 'href' not in link_tag.attrs:
                        continue

                    link = link_tag['href']
                    if not link.startswith('http'):
                        link = 'https://cafef.vn' + link

                    title = link_tag.get('title', link_tag.get_text(strip=True))
                    if not title or len(title) < 15:
                        continue

                    article_block = item.find_parent('article') or item.find_parent('div')
                    desc_tag = None
                    if article_block:
                        desc_tag = article_block.find('p', class_='sapo') or article_block.find('p')

                    snippet = desc_tag.get_text(strip=True) if desc_tag else title

                    articles.append({
                        'title': title,
                        'link': link,
                        'source': 'CafeF',
                        'snippet': snippet[:300],
                        'published_at': datetime.now().isoformat(),
                        'crawled_at': datetime.now().isoformat()
                    })

                    if len(articles) >= max_results:
                        break

                except Exception as e:
                    logger.debug(f"CafeF item error: {e}")
                    continue

            logger.info(f"✅ CafeF: {len(articles)} articles")
            return articles

        except Exception as e:
            logger.error(f"❌ CafeF error: {e}")
            return []

    def search_vnexpress(self, keyword: str, max_results: int = 8) -> List[Dict]:
        """VnExpress - Search"""
        try:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            url = f"https://timkiem.vnexpress.net/?q={encoded}"

            response = requests.get(url, headers=self.headers, timeout=15)
            soup = BeautifulSoup(response.content, 'html.parser')

            articles = []
            items = soup.find_all('article', class_='item-news', limit=max_results * 2)

            keyword_main = keyword.split()[0].lower()

            for item in items:
                try:
                    title_tag = item.find('h3', class_='title-news')
                    if not title_tag:
                        title_tag = item.find('h2')

                    if not title_tag:
                        continue

                    link_tag = title_tag.find('a')
                    if not link_tag or 'href' not in link_tag.attrs:
                        continue

                    title = link_tag.get_text(strip=True)
                    link = link_tag['href']

                    desc_tag = item.find('p', class_='description') or item.find('p')
                    snippet = desc_tag.get_text(strip=True) if desc_tag else title

                    title_snippet_lower = (title + ' ' + snippet).lower()
                    if keyword_main not in title_snippet_lower:
                        continue

                    articles.append({
                        'title': title,
                        'link': link,
                        'source': 'VnExpress',
                        'snippet': snippet[:300],
                        'published_at': datetime.now().isoformat(),
                        'crawled_at': datetime.now().isoformat()
                    })

                    if len(articles) >= max_results:
                        break

                except Exception as e:
                    logger.debug(f"VnExpress item error: {e}")
                    continue

            logger.info(f"✅ VnExpress: {len(articles)} articles")
            return articles

        except Exception as e:
            logger.error(f"❌ VnExpress error: {e}")
            return []

    def get_company_news(self, ticker: str, company_name: str = None, days: int = 30) -> Dict:
        """
        Aggregate from 2 sources

        Args:
            ticker: Mã cổ phiếu (VD: VNM, FPT)
            company_name: Tên công ty
            days: Số ngày lấy tin (mặc định 30)
        """
        if not company_name:
            company_name = ticker

        logger.info(f"🔍 Crawling: {ticker} ({company_name}) - {days} days")

        all_articles = []
        search_query = f"{ticker} {company_name}"

        # 1. CafeF (tag page - best source)
        cafef_articles = self.search_cafef(ticker, max_results=8)
        all_articles.extend(cafef_articles)
        time.sleep(0.8)

        # 2. VnExpress (search works well)
        vnexpress_articles = self.search_vnexpress(search_query, max_results=8)
        all_articles.extend(vnexpress_articles)

        # Remove duplicates
        seen_titles = set()
        unique_articles = []

        for article in all_articles:
            title_norm = re.sub(r'\s+', ' ', article['title'].lower().strip())
            title_norm = re.sub(r'[^\w\s]', '', title_norm)

            if title_norm not in seen_titles and len(title_norm) > 15:
                seen_titles.add(title_norm)
                unique_articles.append(article)

        logger.info(f"✅ Total: {len(unique_articles)} unique articles")

        return {
            'ticker': ticker,
            'company_name': company_name,
            'articles': unique_articles[:15],
            'total': len(unique_articles),
            'timestamp': datetime.now().isoformat(),
            'period': f'Last {days} days',
            'sources': 'CafeF, VnExpress'
        }


class NewsHandler:
    def __init__(self):
        self.crawler = NewsCrawler()
        self.gemini_client = genai.Client(api_key=os.getenv('GOOGLE_API_KEY'))
        logger.info("✅ NewsHandler initialized")

    def analyze_company_news(self, ticker: str, company_name: str = None, days: int = 30) -> dict:
        """
        Analyze company news - Return max 5 article links (diversified sources)

        Args:
            ticker: Mã cổ phiếu
            company_name: Tên công ty
            days: Số ngày lấy tin (mặc định 30)
        """
        try:
            news_data = self.crawler.get_company_news(ticker, company_name, days=days)

            if news_data['total'] == 0:
                return {
                    'ticker': ticker,
                    'company_name': company_name or ticker,
                    'analysis': f'❌ Không tìm thấy tin tức về {ticker} trong {days} ngày qua.',
                    'sentiment': 'neutral',
                    'articles_count': 0
                }

            # Prepare for Gemini (max 10 articles for analysis)
            articles_text = ""
            for i, article in enumerate(news_data['articles'][:10], 1):
                articles_text += f"\n{i}. [{article['source']}] {article['title']}\n"
                articles_text += f"   {article['snippet'][:200]}\n"

            prompt = f"""
                Phân tích tin tức về {company_name or ticker} ({ticker}) trong {days} ngày qua:
                
                {articles_text}
                
                Đưa ra:
                1. Tóm tắt tình hình công ty (2-3 câu)
                2. Sentiment tổng thể (tích cực/tiêu cực/trung lập)
                3. Sự kiện quan trọng (nếu có)
                
                Trả lời ngắn gọn bằng tiếng Việt.
                """

            logger.info("🤖 Analyzing with Gemini...")
            response = self.gemini_client.models.generate_content(
                model='gemini-2.0-flash-exp',
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.3)
            )

            analysis = response.text

            # Detect sentiment
            sentiment = 'neutral'
            if any(w in analysis.lower() for w in ['tích cực', 'tăng', 'lợi nhuận', 'tốt', 'khả quan']):
                sentiment = 'positive'
            elif any(w in analysis.lower() for w in ['tiêu cực', 'giảm', 'lỗ', 'khó khăn', 'sụt']):
                sentiment = 'negative'

            # SELECT 5 ARTICLES WITH DIVERSE SOURCES
            selected_articles = []
            sources_used = set()

            for article in news_data['articles']:
                source = article['source']
                source_count = sum(1 for a in selected_articles if a['source'] == source)
                if source_count >= 3:
                    continue

                selected_articles.append(article)
                sources_used.add(source)

                if len(selected_articles) >= 5:
                    break

            if len(selected_articles) < 5:
                for article in news_data['articles']:
                    if article not in selected_articles:
                        selected_articles.append(article)
                        if len(selected_articles) >= 5:
                            break

            # Build response
            response_text = f"📊 Phân tích {ticker} ({days} ngày qua)\n\n"  # Bỏ **
            response_text += f"{analysis}\n\n"

            sources_list = ', '.join(sorted(sources_used))
            response_text += f"📰 Nguồn tin ({news_data['total']} bài từ {len(sources_used)} nguồn: {sources_list}):\n"  # Bỏ ** và :

            for i, article in enumerate(selected_articles[:5], 1):
                title = article['title'][:60] + ('...' if len(article['title']) > 60 else '')
                response_text += f"\n{i}. [{article['source']}] {title}\n   🔗 {article['link']}\n"

            return {
                'ticker': ticker,
                'company_name': company_name or ticker,
                'analysis': response_text,
                'sentiment': sentiment,
                'articles': selected_articles[:5],
                'articles_count': news_data['total'],
                'timestamp': news_data['timestamp']
            }

        except Exception as e:
            import traceback
            logger.error(f"❌ Error: {traceback.format_exc()}")
            return {
                'error': str(e),
                'ticker': ticker,
                'analysis': f'❌ Lỗi khi phân tích {ticker}. Vui lòng thử lại.'
            }


