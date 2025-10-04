import requests
from bs4 import BeautifulSoup
import time
from urllib.parse import quote
from google import genai
import re


def search_google_for_events(town, num_results=5):
    """
    Search Google for volunteering events in the specified town
    """
    query = f"volunteering events {town} 2024 2025"
    encoded_query = quote(query)

    # Use Google search with user agent to avoid blocking
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    url = f"https://www.google.com/search?q={encoded_query}&num={num_results + 5}"

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        # Extract search result links
        links = []
        for g in soup.find_all('div', class_='g'):
            anchor = g.find('a')
            if anchor and 'href' in anchor.attrs:
                link = anchor['href']
                # Filter out Google's own links and ads
                if link.startswith('http') and 'google.com' not in link:
                    links.append(link)
                    if len(links) >= num_results:
                        break

        return links
    except Exception as e:
        print(f"Error searching Google: {e}")
        return []


def scrape_website_text(url, max_chars=5000):
    """
    Scrape text content from a website
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, 'html.parser')

        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()

        # Get text
        text = soup.get_text()

        # Clean up text
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = ' '.join(chunk for chunk in chunks if chunk)

        # Limit text length to avoid token limits
        if len(text) > max_chars:
            text = text[:max_chars] + "..."

        return text
    except Exception as e:
        print(f"Error scraping {url}: {e}")
        return None


def process_with_gemini(text, url, client):
    """
    Process the scraped text with Google Gemini
    """
    prompt = f"""
    Analyze this volunteer website text and extract the following information:
    1. Volunteer Description: What is the volunteering opportunity about?
    2. Event Time: When does it take place? (dates, times, duration)
    3. Compensation/Benefits: Any compensation, benefits, or perks mentioned?
    4. How to Sign Up: How can someone register or get involved?

    If any information is not found, indicate "Not specified".

    Website URL: {url}

    Text to analyze:
    {text[:3000]}  # Limit text to avoid token limits

    Please format the response clearly with headers for each section.
    """

    try:
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=prompt,
        )
        return response.text
    except Exception as e:
        print(f"Error processing with Gemini: {e}")
        return None


def main():
    # Get town input from user
    town = input("Enter the town/city name to search for volunteering events: ").strip()

    if not town:
        print("Please enter a valid town name.")
        return

    print(f"\nSearching for volunteering events in {town}...")

    # Search Google for events
    links = search_google_for_events(town, num_results=5)

    if not links:
        print("No volunteering events found. Please try a different search term.")
        return

    print(f"Found {len(links)} potential volunteering websites.\n")

    # Initialize Gemini client
    try:
        client = genai.Client()
    except Exception as e:
        print(f"Error initializing Gemini client: {e}")
        print("Please make sure you have set up your Google AI API key properly.")
        return

    # Process each link
    successful_events = 0
    for i, url in enumerate(links[:5], 1):  # Process up to 5 links
        print(f"\n{'=' * 60}")
        print(f"Processing Event {i}/{min(len(links), 5)}")
        print(f"URL: {url}")
        print("-" * 60)

        # Scrape website text
        text = scrape_website_text(url)

        if text and len(text) > 100:  # Only process if we got meaningful content
            # Process with Gemini
            result = process_with_gemini(text, url, client)

            if result:
                print(result)
                successful_events += 1
            else:
                print("Could not process this website with Gemini.")
        else:
            print("Could not extract sufficient text from this website.")

        # Add delay to avoid rate limiting
        if i < len(links):
            time.sleep(2)

    print(f"\n{'=' * 60}")
    print(f"Successfully processed {successful_events} volunteering events in {town}.")


if __name__ == "__main__":
    main()