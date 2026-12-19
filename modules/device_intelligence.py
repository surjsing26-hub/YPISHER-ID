def classify_user_agent(user_agent):
    """Classify a user-agent string supplied explicitly by the local operator."""
    value = user_agent.lower()
    browser = "Other / unknown"
    for marker, name in (
        ("edg/", "Edge"),
        ("opr/", "Opera"),
        ("firefox/", "Firefox"),
        ("chrome/", "Chrome"),
        ("safari/", "Safari"),
    ):
        if marker in value:
            browser = name
            break
    operating_system = "Other / unknown"
    for marker, name in (
        ("windows", "Windows"),
        ("android", "Android"),
        ("iphone", "iOS"),
        ("ipad", "iPadOS"),
        ("mac os", "macOS"),
        ("linux", "Linux"),
    ):
        if marker in value:
            operating_system = name
            break
    category = "mobile" if any(item in value for item in ("mobile", "iphone", "android")) else "desktop/tablet"
    return {"browser": browser, "operating_system": operating_system, "category": category}