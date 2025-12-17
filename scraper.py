from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
import requests
import json
import time
import os

def setup_driver():
    options = webdriver.ChromeOptions()
    options.add_argument('--disable-background-timer-throttling')
    options.add_argument('--disable-backgrounding-occluded-windows')
    options.add_argument('--disable-renderer-backgrounding')
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    return webdriver.Chrome(options=options)

def scroll_to_load_all(driver):
    """Scroll incrementally to trigger lazy loading"""
    total_height = driver.execute_script("return document.body.scrollHeight")
    current = 0
    step = 500  # pixels per scroll
    
    while current < total_height:
        for i in range(10): 
            current += step
            driver.execute_script(f"window.scrollTo(0, {current});")
            time.sleep(1)
            new_height = driver.execute_script("return document.body.scrollHeight") 
            if total_height != new_height:

                break
        # Update total height in case more content loaded
        total_height = new_height
    
    time.sleep(3)  # final wait for any stragglers

def get_all_property_links(driver):
    """Extract all property URLs from the listing page"""
    driver.get("https://www.javea.properties/properties/?jsf=jet-engine&tax=property-cities:259")
    scroll_to_load_all(driver)
    
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    links = []
    
    # Find all property links - they're in h3 tags with links to /properties/
    for a in soup.find_all('a', href=True):
        href = a['href']
        if '/properties/' in href and href not in links and href != 'https://www.javea.properties/properties/':
            links.append(href)
    
    # Dedupe while preserving order
    return list(dict.fromkeys(links))

def scrape_property(driver, url):
    """Scrape a single property page"""
    driver.get(url)
    time.sleep(2)
    
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    
    property_data = {
        'url': url,
        'title': '',
        'ref': '',
        'price': '',
        'bedrooms': '',
        'bathrooms': '',
        'plot_size': '',
        'build_size': '',
        'has_pool': '',
        'sea_view': '',
        'description': '',
        'features': [],
        'images': []
    }
    
    # Title
    h1 = soup.find('h1')
    if h1:
        property_data['title'] = h1.get_text(strip=True)
    
    # Price
    for el in soup.find_all(['h2', 'span', 'div']):
        text = el.get_text(strip=True)
        if '€' in text and any(c.isdigit() for c in text):
            property_data['price'] = text
            break
    
    # Reference - look for JP followed by numbers
    page_text = soup.get_text()
    import re
    ref_match = re.search(r'JP\d+', page_text)
    if ref_match:
        property_data['ref'] = ref_match.group()
    
    # Description
    desc_header = soup.find(string=re.compile('Description', re.I))
    if desc_header:
        parent = desc_header.find_parent()
        if parent:
            next_el = parent.find_next_sibling()
            if next_el:
                property_data['description'] = next_el.get_text(strip=True)
    
    # Features
    features_header = soup.find(string=re.compile('Features', re.I))
    if features_header:
        parent = features_header.find_parent()
        if parent:
            next_el = parent.find_next_sibling()
            if next_el:
                property_data['features'] = [li.get_text(strip=True) for li in next_el.find_all(['li', 'p'])]
    
    # Images - get actual image URLs, not base64 placeholders
    for img in soup.find_all('img'):
        src = img.get('data-src') or img.get('src', '')
        if src and 'wp-content/uploads' in src and 'base64' not in src:
            if src not in property_data['images']:
                property_data['images'].append(src)
    
    # Also check for links to images (gallery)
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'wp-content/uploads' in href and any(ext in href.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
            if href not in property_data['images']:
                property_data['images'].append(href)
    
    return property_data

def download_images(property_data, output_dir="scraped_data"):
    """Download all images for a property"""
    ref = property_data['ref'] or 'unknown'
    img_dir = os.path.join(output_dir, 'images', ref)
    os.makedirs(img_dir, exist_ok=True)
    
    downloaded = []
    for i, url in enumerate(property_data['images']):
        try:
            response = requests.get(url, timeout=10)
            ext = url.split('.')[-1].split('?')[0]
            filename = f"{ref}_{i}.{ext}"
            filepath = os.path.join(img_dir, filename)
            
            with open(filepath, 'wb') as f:
                f.write(response.content)
            downloaded.append(filepath)
        except Exception as e:
            print(f"  Failed to download {url}: {e}")
    
    return downloaded

def main():
    output_dir = "scraped_data"
    os.makedirs(output_dir, exist_ok=True)
    
    driver = setup_driver()
    
    try:
        print("Getting all property links...")
        links = get_all_property_links(driver)
        print(f"Found {len(links)} properties")
        
        all_properties = []
        
        for i, url in enumerate(links):
            print(f"[{i+1}/{len(links)}] Scraping {url}")
            
            try:
                data = scrape_property(driver, url)
                print(f"  Title: {data['title']}, Price: {data['price']}, Images: {len(data['images'])}")
                
                # Download images
                local_images = download_images(data, output_dir)
                data['local_images'] = local_images
                
                all_properties.append(data)
                
                # Save progress every 10 properties
                if (i + 1) % 10 == 0:
                    with open(f"{output_dir}/properties.json", 'w', encoding='utf-8') as f:
                        json.dump(all_properties, f, indent=2, ensure_ascii=False)
                
            except Exception as e:
                print(f"  Error: {e}")
                all_properties.append({'url': url, 'error': str(e)})
        
        # Final save
        with open(f"{output_dir}/properties.json", 'w', encoding='utf-8') as f:
            json.dump(all_properties, f, indent=2, ensure_ascii=False)
        
        print(f"\nDone! Scraped {len(all_properties)} properties to {output_dir}/")
        
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
