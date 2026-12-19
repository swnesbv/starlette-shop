import os
import sys
from urllib.request import urlopen

from bs4 import BeautifulSoup


def generate_avatar(url, email="user"):
    with urlopen(url, timeout=10) as response:
        soup = BeautifulSoup(response, "html.parser")
    svg = soup.svg
    if svg is None:
        print(" no svg found..")
        return
    # путь должен совпадать с шаблоном auth/avatar.html ({email})
    save_path = f"./static/avatar/{email}/"
    os.makedirs(save_path, exist_ok=True)
    with open(save_path + "avatar.svg", "w", encoding="utf-8") as f:
        f.write(str(svg))
    print(" avatar generated successfully..")


if __name__ == "__main__":
    email = sys.argv[1] if len(sys.argv) > 1 else "user"
    generate_avatar("http://localhost:8000/account/avatar", email)
