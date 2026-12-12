
import ipaddress
import re
from urllib.parse import urlsplit

FEATURE_NAMES = [
    "URLLength",
    "DomainLength",
    "IsDomainIP",
    "TLDLength",
    "NoOfSubDomain",
    "NoOfLettersInURL",
    "LetterRatioInURL",
    "NoOfDegitsInURL",
    "DegitRatioInURL",
    "NoOfEqualsInURL",
    "NoOfQMarkInURL",
    "NoOfAmpersandInURL",
    "NoOfOtherSpecialCharsInURL",
    "SpacialCharRatioInURL",
    "IsHTTPS",
]

def extract_url_features(url: str) -> dict:
    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL must be a non-empty string")

    url = url.strip()
    parsed = urlsplit(url)

    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("Only HTTP and HTTPS URLs are supported")

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("URL must contain a hostname")

    hostname = hostname.lower()
    url_length = len(url)
    domain_length = len(hostname)

    try:
        ipaddress.ip_address(hostname)
        is_domain_ip = 1
    except ValueError:
        is_domain_ip = 0

    domain_parts = hostname.split(".")
    tld_length = len(domain_parts[-1]) if not is_domain_ip else 0
    no_of_subdomains = max(0, len(domain_parts) - 2) if not is_domain_ip else 0

    letters = len(re.findall(r"[A-Za-z]", url))
    digits = len(re.findall(r"[0-9]", url))
    special_chars = len(re.findall(r"[^A-Za-z0-9]", url))

    return {
        "URLLength": url_length,
        "DomainLength": domain_length,
        "IsDomainIP": is_domain_ip,
        "TLDLength": tld_length,
        "NoOfSubDomain": no_of_subdomains,
        "NoOfLettersInURL": letters,
        "LetterRatioInURL": letters / url_length,
        "NoOfDegitsInURL": digits,
        "DegitRatioInURL": digits / url_length,
        "NoOfEqualsInURL": url.count("="),
        "NoOfQMarkInURL": url.count("?"),
        "NoOfAmpersandInURL": url.count("&"),
        "NoOfOtherSpecialCharsInURL": special_chars,
        "SpacialCharRatioInURL": special_chars / url_length,
        "IsHTTPS": int(parsed.scheme.lower() == "https"),
    }


if __name__ == "__main__":
    test_url = "https://www.example.com/login?user=test"

    features = extract_url_features(test_url)

    for name in FEATURE_NAMES:
        print(f"{name}: {features[name]}")
