import re
from dataclasses import dataclass

from noutmetr.catalog.components import clean, key


@dataclass(frozen=True)
class Platform:
    name: str
    brand: str
    identity: str
    source: str
    ram_type: str = "DDR5"
    ram_slots: int | None = 2
    ram_max: int | None = 32
    soldered: int = 0
    ssd_form: str = ""
    ssd_locked: bool = False


def lenovo(name, mtm, product, *, ssd="", limit=32, slots=2, soldered=0):
    return Platform(name, "Lenovo", rf"(?:{mtm})[A-Z0-9]{{6}}",
                    "https://psref.lenovo.com/Product/" + product,
                    ram_slots=slots, ram_max=limit, soldered=soldered, ssd_form=ssd)


def asus(name, code, page, *, typ="DDR5", slots=2, limit=32, ssd=""):
    return Platform(name, "ASUS", code, page, typ, slots, limit, ssd_form=ssd)


def msi(name, code, page, typ="DDR5"):
    return Platform(name, "MSI", code, "https://www.msi.com/" + page, typ, 2, 64)


PLATFORMS = (
    lenovo("ThinkBook 16 G8 IAL", "21SK", "ThinkBook/ThinkBook_16_G8_IAL", ssd="2280", limit=64),
    lenovo("ThinkBook 16 G8 IRL", "21SH|21TW", "ThinkBook/ThinkBook_16_G8_IRL", ssd="2280", limit=64),
    lenovo("ThinkBook 14 G8 IAL", "21SJ", "ThinkBook/ThinkBook_14_G8_IAL", ssd="2280", limit=64),
    lenovo("ThinkBook 14 G8 IRL", "21SG", "ThinkBook/ThinkBook_14_G8_IRL", ssd="2280", limit=64),
    lenovo("ThinkBook 16 G6 IRL", "21KH|21NR", "ThinkBook/ThinkBook_16_G6_IRL", ssd="2280"),
    lenovo("ThinkBook 16 G7 ARP", "21MW", "ThinkBook/ThinkBook_16_G7_ARP", ssd="2280"),
    lenovo("ThinkBook 14 G7 ARP", "21MV", "ThinkBook/ThinkBook_14_G7_ARP", ssd="2280", limit=64),
    lenovo("ThinkPad E16 Gen 2 AMD", "21M5|21M6", "ThinkPad/ThinkPad_E16_Gen_2_AMD", ssd="2242"),
    lenovo("ThinkPad E16 Gen 2 Intel", "21MA|21MB", "ThinkPad/ThinkPad_E16_Gen_2_Intel", ssd="2242"),
    lenovo("ThinkPad E16 Gen 3 Intel", "21SS|21TF", "ThinkPad/ThinkPad_E16_Gen_3_Intel", ssd="2242"),
    lenovo("ThinkPad E14 Gen 7 Intel", "21SX|21SY", "ThinkPad/ThinkPad_E14_Gen_7_Intel", ssd="2242"),
    lenovo("ThinkPad T14 Gen 5 AMD", "21MC|21MD", "ThinkPad/ThinkPad_T14_Gen_5_AMD", ssd="2280", limit=64),
    lenovo("ThinkPad T14 Gen 5 Intel", "21ML|21MM", "ThinkPad/ThinkPad_T14_Gen_5_Intel", ssd="2280", limit=64),
    lenovo("Lenovo V15 G5 IRL", "83HF|83GW", "Lenovo/Lenovo_V15_G5_IRL", ssd="2242"),
    lenovo("LOQ 15ARP9", "83JC", "LOQ/LOQ_15ARP9", ssd="2242"),
    lenovo("LOQ 15IRX10", "83JE", "LOQ/LOQ_15IRX10", ssd="2242"),
    lenovo("IdeaPad Slim 3 16IRH10", "83K2", "IdeaPad_Slim_3_16IRH10", limit=24, slots=1, soldered=8),
    asus("ExpertBook P1 P1503CVA", "P1503CVA",
         "https://www.asus.com/laptops/for-work/expertbook/expertbook-p1-p1503/techspec/", ssd="2280", limit=64),
    asus("ExpertBook B1 B1503CVA", "B1503CVA",
         "https://www.asus.com/uk/laptops/for-work/expertbook/asus-expertbook-b1-b1503/techspec/", ssd="2280", limit=64),
    asus("TUF Gaming A18 FA808", r"FA808(?:UH|UP|PP)",
         "https://www.asus.com/laptops/for-gaming/tuf-gaming/asus-tuf-gaming-a18-2025/techspec/", limit=64),
    asus("TUF Gaming A16 FA608", r"FA608(?:UH[I]?|UP|PP|UM[I]?)",
         "https://www.asus.com/laptops/for-gaming/tuf-gaming/asus-tuf-gaming-a16-2025/techspec/", limit=64),
    asus("TUF Gaming F16 FX608", r"FX608(?:JMI|JMR|JM|JHI)",
         "https://www.asus.com/au/laptops/for-gaming/tuf-gaming/asus-tuf-gaming-f16-2025/techspec/", limit=64),
    asus("TUF Gaming F17 FX707VJB", "FX707VJB",
         "https://www.asus.com/us/laptops/for-gaming/tuf-gaming/asus-tuf-gaming-f17-2023/techspec/"),
    asus("TUF Gaming F17 FX707VUR", "FX707VUR",
         "https://shop.asus.com/tw/90nr0cs5-m00h10-asus-tuf-gaming-f17-2023.html"),
    Platform("Acer Nitro V ANV15-52-70LN", "Acer", r"ANV15-\s*52-\s*70LN",
             "https://www.acer.com/ae-en/laptops/nitro/nitro-v-15/pdp/NH.QV2EM.001"),
    Platform("Acer Nitro V ANV15-52-92DD", "Acer", r"ANV15-\s*52-\s*92DD",
             "https://www.acer.com/ae-en/laptops/nitro/nitro-v-15/pdp/NH.QZ8EM.001", ram_type="DDR4"),
    asus("Vivobook 15 X1504", r"X1504(?:VA|MA)",
         "https://www.asus.com/laptops/for-home/vivobook/asus-vivobook-15-x1504/techspec/",
         slots=None, limit=16),
    msi("MSI Modern 15 F1MG", "F1MG", "Business-Productivity/Modern-15-F1MX/Specification", "DDR4"),
    msi("MSI Modern 15 F1MXG", "F1MXG", "Business-Productivity/Modern-15-F1MX/Specification"),
    msi("MSI Thin 15 B2RVE", "B2RVE", "Laptop/Thin-15-B2RX/Specification", "DDR4"),
    msi("MSI Thin 15 B13V", r"B13(?:VE|UCX?)", "Laptop/Thin-15-B13VX/Specification", "DDR4"),
    Platform("MSI Cyborg 15 C2WE/C2WF", "MSI", r"Cyborg\s+15\s+C2W[EF]",
             "https://www.msi.com/news/detail/MSI-Unveils-New-Raider-and-Crosshair-Gaming-Laptops-with-Up-to-300W-Combined-Power--Delivering-Industry-leading-Performance--148460"),
    msi("MSI Katana 17 B2RVEK", "B2RVEK", "Laptop/Katana-17-B2RX/Specification"),
    msi("MSI Cyborg 17 B2RW", r"B2RW[EFG]KG", "Laptop/Cyborg-17-B2RWX/Specification"),
    Platform("HP ProBook 440 G11", "HP", r"ProBook\s+440\s+G11",
             "https://support.hp.com/hk-en/document/ish_10396681-10396727-16"),
    Platform("HP ProBook 460 G11", "HP", r"ProBook\s+460\s+G11",
             "https://support.hp.com/us-en/document/ish_10396742-10396786-16"),
    Platform("HP ProBook 4 G1i 16", "HP", r"ProBook\s+4\s+G1i\s+16",
             "https://support.hp.com/de-de/document/ish_12134580-12140777-16"),
    Platform("MacBook Neo", "Apple", r"MacBook\s+Neo", "https://support.apple.com/en-us/126520",
             ram_type="Unified", ram_slots=0, ram_max=0, ssd_locked=True),
    Platform("MacBook с Apple Silicon", "Apple", r"MacBook\s+(?:Air|Pro)",
             "https://www.apple.com/macbook-air/specs/", ram_type="Unified", ram_slots=0, ram_max=0, ssd_locked=True),
)

MATCHERS = tuple((platform, key("brand", platform.brand),
                  re.compile(rf"(?<![A-Z0-9])(?:{platform.identity})(?![A-Z0-9])", re.I | re.ASCII))
                 for platform in PLATFORMS)


def platform_for(row):
    name = clean(row.get("name") or "")
    brand = key("brand", row.get("brand") or "")
    cpu = clean(row.get("cpu") or "")
    for platform, brand_key, matcher in MATCHERS:
        if brand != brand_key or not matcher.search(name):
            continue
        if platform.brand == "Apple" and not re.search(r"(?:\bM[1-9]\b|\bA18\b)", cpu, re.I):
            continue
        if platform.name in {"ThinkPad E16 Gen 3 Intel", "ThinkPad E14 Gen 7 Intel"}:
            if not re.search(r"Core\s+(?:Ultra\s+)?[3579]\s+(?:1\d{2,4}|2\d{2})[A-Z]{0,3}\b", cpu, re.I):
                continue
            if re.search(r"Core\s+Ultra\s+[3579]\s+2\d{2}V\b", cpu, re.I):
                continue
        return platform
    return None
