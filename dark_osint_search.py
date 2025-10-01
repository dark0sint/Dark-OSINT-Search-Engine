import requests
from bs4 import BeautifulSoup
import re
import threading
import queue
import time

# Tor SOCKS5 proxy
PROXIES = {
    'http': 'socks5h://127.0.0.1:9050',
    'https': 'socks5h://127.0.0.1:9050'
}

# Seed URLs to start crawling (example .onion sites)
SEED_URLS = [
    'http://expyuzz4wqqyqhjn.onion/',  # DuckDuckGo Tor search engine
    # Add more .onion URLs here
]

# Simple in-memory index: {word: set(urls)}
index = {}

# Visited URLs to avoid loops
visited = set()

# Thread-safe queue for URLs to crawl
url_queue = queue.Queue()

# Lock for index updates
index_lock = threading.Lock()

def clean_text(text):
    # Remove non-alphanumeric characters and lowercase
    return re.findall(r'\b\w+\b', text.lower())

def crawl_url(url):
    try:
        print(f"Crawling: {url}")
        resp = requests.get(url, proxies=PROXIES, timeout=15)
        if resp.status_code != 200:
            print(f"Failed to fetch {url} with status {resp.status_code}")
            return []

        soup = BeautifulSoup(resp.text, 'html.parser')

        # Extract text and index words
        text = soup.get_text(separator=' ')
        words = clean_text(text)

        with index_lock:
            for word in words:
                if word not in index:
                    index[word] = set()
                index[word].add(url)

        # Extract links to other .onion pages
        links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            if href.startswith('http') and '.onion' in href:
                links.append(href)
            elif href.startswith('/') and url.endswith('/'):
                links.append(url + href.lstrip('/'))

        return links

    except Exception as e:
        print(f"Error crawling {url}: {e}")
        return []

def worker():
    while True:
        url = url_queue.get()
        if url is None:
            break
        if url in visited:
            url_queue.task_done()
            continue
        visited.add(url)
        new_links = crawl_url(url)
        for link in new_links:
            if link not in visited:
                url_queue.put(link)
        url_queue.task_done()

def search(query):
    query_words = clean_text(query)
    results = None
    with index_lock:
        for word in query_words:
            if word in index:
                if results is None:
                    results = index[word].copy()
                else:
                    results &= index[word]
            else:
                results = set()
                break
    return results if results else set()

def main():
    print("Starting Dark OSINT Search Engine prototype")
    for url in SEED_URLS:
        url_queue.put(url)

    # Start crawler threads
    threads = []
    for _ in range(4):
        t = threading.Thread(target=worker)
        t.start()
        threads.append(t)

    # Let crawler run for some time (e.g., 60 seconds)
    try:
        time.sleep(60)
    except KeyboardInterrupt:
        print("Interrupted by user")

    # Stop workers
    for _ in threads:
        url_queue.put(None)
    for t in threads:
        t.join()

    print("Crawling finished. You can now search.")

    while True:
        query = input("Search query (or 'exit'): ").strip()
        if query.lower() == 'exit':
            break
        results = search(query)
        if results:
            print(f"Found {len(results)} result(s):")
            for r in results:
                print(f" - {r}")
        else:
            print("No results found.")

if __name__ == '__main__':
    main()
