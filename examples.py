"""A reference configuration for the defense, not an unseen test record."""
MSI = {
    "Model": "MSI Modern 14 C12M-670IN Laptop (12th Gen Core i7/ 8GB/ 512GB SSD/ Win11 Home) Price",
    "Generation": "12th Gen Intel Core i7 1255U",
    "Core": "10 Cores (2P + 8E), 12 Threads",
    "Ram": "8 GB DDR4 RAM",
    "SSD": "512 GB SSD",
    "Display": "14 inches, 1920 x 1080 pixels",
    "Graphics": "Intel Integrated Iris Xe",
    "OS": "Windows 11 OS",
    "Warranty": "1 Year Warranty",
}
SOURCE = "https://www.smartprix.com/laptops/msi-modern-14-c12m-670in-laptop-12th-gen-ppd1p1pmtrpn"

MAC = {
    "Model": "Apple MacBook Air 2022 Laptop (Apple M2/ 8GB/ 256GB SSD/ MacOS)",
    "Generation": "Apple M2",
    "Core": "Octa Core (4P + 4E)",
    "Ram": "8 GB RAM",
    "SSD": "256 GB SSD",
    "Display": "13.6 inches, 2560 x 1664 pixels",
    "Graphics": "Apple 8 Core GPU",
    "OS": "Mac OS",
    "Warranty": "1 Year Warranty",
}
PRESETS = {
    "Демо: MSI Modern 14 C12M-670IN": (MSI, SOURCE),
    "Демо: MacBook Air M2 (2022)": (MAC, "https://support.apple.com/en-us/111867"),
}
CUSTOM = "Своя конфигурация"
