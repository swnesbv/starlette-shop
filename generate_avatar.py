import os
from urllib.request import urlopen

from bs4 import BeautifulSoup


def generate_avatar(url):
    with urlopen(url, timeout=10) as response:
        soup = BeautifulSoup(response, "html.parser")
    svg = soup.svg
    if svg is None:
        print(" no svg found..")
        return
    save_path = "./static/avatar/user/"
    os.makedirs(save_path, exist_ok=True)
    with open(save_path + "avatar.svg", "w", encoding="utf-8") as f:
        f.write(str(svg))
    print(" avatar generated successfully..")


if __name__ == "__main__":
    generate_avatar("http://localhost:8000/account/avatar")
