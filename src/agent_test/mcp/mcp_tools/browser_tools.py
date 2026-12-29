import json
import os
import re
import subprocess
import sys
import urllib.request

from time import sleep

from selenium import webdriver
from bs4 import BeautifulSoup, Comment
from mcp.server.fastmcp import FastMCP
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

mcp = FastMCP(log_level="WARNING")

# 此方法会弹出人机验证
def search_in_baidu(query: str):
    driver = webdriver.Chrome()
    try:
        driver.get("https://www.baidu.com/")

        # text_box = driver.find_element(By.ID, "chat-textarea")
        # submit_button = driver.find_element(By.ID, "ci-submit-button")
        # title = driver.title
        # url = driver.current_url
        # name = driver.name
        # print(title, url, name)
        # driver.implicitly_wait(2.5)  # 最多等待2.5秒，极短时间结束任务。

        # 等页面加载好再找元素
        text_box = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.ID, "chat-textarea"))
        )

        submit_button = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.ID, "ci-submit-button"))
        )

        text_box.send_keys(query)
        submit_button.click()

        sleep(10)

    except Exception as e:
        print(e)
    finally:
        driver.quit()


def get_chrome_instance():
    ensure_debug_chrome()
    chrome_options = Options()
    chrome_options.add_experimental_option("debuggerAddress", f"127.0.0.1:{CHROME_DEBUG_PORT}")
    driver = webdriver.Chrome(options=chrome_options)
    print(driver.get_window_size(), file=sys.stderr)
    print(f"成功连接到Chrome浏览器，当前URL：{driver.current_url}", file=sys.stderr)
    return driver

def open_chrome():
    driver = get_chrome_instance()
    driver.get("https://www.baidu.com/")

    # window.open 由脚本触发没有用户手势，会被浏览器弹窗拦截；新建标签页用 WebDriver 自带接口
    driver.switch_to.new_window("tab")
    driver.get("https://www.qq.com/")

    # 获取所有句柄
    all_handles = driver.window_handles

    # 切换句柄
    driver.switch_to.window(all_handles[-1])
    print(driver.current_url)
    driver.close()

    driver.switch_to.window(all_handles[0])
    print(driver.current_url)


# 以下方法正常
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROME_DEBUG_PORT = 19222
CHROME_DEBUG_PROFILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "tools", ".temp", "chrome-profile")
)

def _debug_chrome_ready() -> bool:
    """调试端口有可用的页面才算就绪，避免连到没有页面的 headless 实例"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{CHROME_DEBUG_PORT}/json/list", timeout=1) as resp:
            pages = json.load(resp)
        return any(page.get("type") == "page" for page in pages)
    except Exception:
        return False


def ensure_debug_chrome() -> None:
    """确保带调试端口的 Chrome 已启动，首次需要在该窗口手动通过验证"""
    if _debug_chrome_ready():
        return
    if not os.path.exists(CHROME_PATH):
        raise RuntimeError(f"未找到 Chrome：{CHROME_PATH}")
    os.makedirs(CHROME_DEBUG_PROFILE, exist_ok=True)
    subprocess.Popen(
        [
            CHROME_PATH,
            f"--remote-debugging-port={CHROME_DEBUG_PORT}",
            f"--user-data-dir={CHROME_DEBUG_PROFILE}",
            "--remote-allow-origins=*",
            "--no-first-run",
            "--no-default-browser-check",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(40):
        if _debug_chrome_ready():
            return
        sleep(0.25)
    raise RuntimeError("启动调试 Chrome 超时")

@mcp.tool(description="search query word in Baidu")
def search_in_baidu_attached(query: str):
    ensure_debug_chrome()

    options = Options()
    options.add_experimental_option("debuggerAddress", f"127.0.0.1:{CHROME_DEBUG_PORT}")
    driver = webdriver.Chrome(options=options)
    try:
        driver.get("https://www.baidu.com/")

        text_box = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.ID, "chat-textarea"))
        )
        submit_button = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.ID, "ci-submit-button"))
        )

        text_box.send_keys(query)
        submit_button.click()

        WebDriverWait(driver, 5).until(
            EC.title_contains(query[:10])
        )

        # 翻页优化
        page_text_list = []
        for i in range(3):
            if i > 0:
                next_button = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "#page a[class*='next']"))
                )
                next_button.click()
                sleep(3)
                WebDriverWait(driver, 5).until(
                    lambda d: d.find_element(By.CSS_SELECTOR, "#page strong").text.strip() == str(i + 1)
                )

                # 滚动优化
                last_height = driver.execute_script("return document.body.scrollHeight")
                while True:
                    driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
                    sleep(1)

                    # 检查是否加载完成
                    new_height = driver.execute_script("return document.body.scrollHeight")
                    if new_height == last_height:
                        break
                    last_height = new_height

            WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.ID, "container"))
            )

            page_content = driver.find_element(By.ID, "container")

            page_text = page_content.get_attribute("innerHTML")
            page_text_list.append(f"第 {i + 1} 页" + page_text + "\n --- \n")

        html = '\n'.join(page_text_list)

        return pretty_html(html)

    except Exception as e:
        return f"百度搜索失败: {e}"
    finally:
        try:
            # attached 模式下 driver.quit() 关不掉外部启动的 Chrome，要用 CDP 的 Browser.close
            driver.execute_cdp_cmd("Browser.close", {})
        except Exception:
            pass
        try:
            driver.service.stop()
        except Exception:
            pass

_HIDDEN_STYLE_RE = re.compile(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)", re.IGNORECASE)
_DROP_TAGS = [
    "script", "style", "link", "meta", "noscript", "iframe", "template",
    "symbol", "path", "canvas", "svg", "img", "input", "textarea", "select", "button",
]

def pretty_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    # 移除指定标签
    for tag in soup(_DROP_TAGS):
        tag.decompose()

    # 移除 display:none / visibility:hidden / hidden 的不可见标签
    for tag in soup.find_all(style=True):
        if tag.attrs is None:
            continue
        if _HIDDEN_STYLE_RE.search(tag.get("style", "")):
            tag.decompose()
    for tag in soup.find_all(hidden=True):
        if tag.attrs is not None:
            tag.decompose()

    # 移除所有代码注释
    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()

    # 移除无用的属性，链接只保留 href；无效链接拆掉标签但保留文字
    for tag in soup.find_all(True):
        if tag.attrs is None:
            continue
        if tag.name == "a":
            href = (tag.get("href") or "").strip()
            if not href or href == "/" or href.lower().startswith("javascript:"):
                tag.unwrap()
            else:
                tag.attrs = {"href": href}
        else:
            tag.attrs = {}

    # 自底向上移除清洗后变空的标签（保留链接、换行和分割线）
    for tag in reversed(soup.find_all(True)):
        if tag.attrs is None or tag.name in ("br", "hr"):
            continue
        if not tag.get_text(strip=True) and not tag.find(["a", "br", "hr"]):
            tag.decompose()

    return soup.prettify()

if __name__ == '__main__':
    mcp.run(transport="stdio")
    # search_in_baidu_attached("今天的天气")
    # open_chrome()

