"""All 63 historical Vietnamese provinces/cities mapped to the 34 current administrative units."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class ProvinceRecord:
    historical_code: str
    historical_name_vi: str
    historical_name_en: str
    current_code: str
    current_name_vi: str
    current_name_en: str
    region: str
    slug: str
    is_merged: bool
    merge_note: str
    aliases: Tuple[str, ...] = ()


# Complete 63 historical provinces/cities -> 34 current administrative equivalents (effective July 2025)
PROVINCES_63_TO_34: Tuple[ProvinceRecord, ...] = (
    # --- 11 Unchanged Administrative Units ---
    ProvinceRecord("VN-HN-OLD", "Hà Nội", "Hanoi", "VN-HN", "Hà Nội", "Hanoi", "Đồng bằng sông Hồng", "ha-noi", False, "Unchanged centrally governed city", ("ha noi", "hanoi", "hn", "tp ha noi", "tp. ha noi", "cau giay", "quan cau giay", "dong da", "quan dong da", "ba dinh", "hoan kiem", "thanh xuan", "nam tu liem", "bac tu liem", "hai ba trung", "long bien", "ha dong", "hoang mai", "tay ho")),
    ProvinceRecord("VN-HUE-OLD", "Thừa Thiên Huế", "Thua Thien Hue", "VN-HUE", "Huế", "Hue", "Bắc Trung Bộ", "hue", False, "Upgraded to centrally governed city of Hue", ("thua thien hue", "hue", "tp hue")),
    ProvinceRecord("VN-CB-OLD", "Cao Bằng", "Cao Bang", "VN-CB", "Cao Bằng", "Cao Bang", "Trung du miền núi phía Bắc", "cao-bang", False, "Unchanged", ("cao bang",)),
    ProvinceRecord("VN-DB-OLD", "Điện Biên", "Dien Bien", "VN-DB", "Điện Biên", "Dien Bien", "Trung du miền núi phía Bắc", "dien-bien", False, "Unchanged", ("dien bien", "dien bien phu")),
    ProvinceRecord("VN-LAI-OLD", "Lai Châu", "Lai Chau", "VN-LAI", "Lai Châu", "Lai Chau", "Trung du miền núi phía Bắc", "lai-chau", False, "Unchanged", ("lai chau",)),
    ProvinceRecord("VN-SL-OLD", "Sơn La", "Son La", "VN-SL", "Sơn La", "Son La", "Trung du miền núi phía Bắc", "son-la", False, "Unchanged", ("son la",)),
    ProvinceRecord("VN-LS-OLD", "Lạng Sơn", "Lang Son", "VN-LS", "Lạng Sơn", "Lang Son", "Trung du miền núi phía Bắc", "lang-son", False, "Unchanged", ("lang son",)),
    ProvinceRecord("VN-QN-OLD", "Quảng Ninh", "Quang Ninh", "VN-QN", "Quảng Ninh", "Quang Ninh", "Đồng bằng sông Hồng", "quang-ninh", False, "Unchanged", ("quang ninh", "ha long", "cam pha", "uong bi", "mong cai")),
    ProvinceRecord("VN-TH-OLD", "Thanh Hóa", "Thanh Hoa", "VN-TH", "Thanh Hoá", "Thanh Hoa", "Bắc Trung Bộ", "thanh-hoa", False, "Unchanged", ("thanh hoa", "nghi son")),
    ProvinceRecord("VN-NA-OLD", "Nghệ An", "Nghe An", "VN-NA", "Nghệ An", "Nghe An", "Bắc Trung Bộ", "nghe-an", False, "Unchanged", ("nghe an", "vinh")),
    ProvinceRecord("VN-HT-OLD", "Hà Tĩnh", "Ha Tinh", "VN-HT", "Hà Tĩnh", "Ha Tinh", "Bắc Trung Bộ", "ha-tinh", False, "Unchanged", ("ha tinh", "vung ang", "ky anh")),

    # --- 52 Historical Provinces Consolidated into 23 Current Units ---
    # 12. Tuyên Quang = Tuyên Quang + Hà Giang
    ProvinceRecord("VN-TQ-OLD", "Tuyên Quang", "Tuyen Quang", "VN-TQ", "Tuyên Quang", "Tuyen Quang", "Trung du miền núi phía Bắc", "tuyen-quang", True, "Merged Tuyên Quang + Hà Giang -> Tuyên Quang", ("tuyen quang",)),
    ProvinceRecord("VN-HG-OLD", "Hà Giang", "Ha Giang", "VN-TQ", "Tuyên Quang", "Tuyen Quang", "Trung du miền núi phía Bắc", "tuyen-quang", True, "Merged into Tuyên Quang", ("ha giang",)),

    # 13. Lào Cai = Lào Cai + Yên Bái
    ProvinceRecord("VN-LCH-OLD", "Lào Cai", "Lao Cai", "VN-LCH", "Lào Cai", "Lao Cai", "Trung du miền núi phía Bắc", "lao-cai", True, "Merged Lào Cai + Yên Bái -> Lào Cai", ("lao cai", "sa pa")),
    ProvinceRecord("VN-YB-OLD", "Yên Bái", "Yen Bai", "VN-LCH", "Lào Cai", "Lao Cai", "Trung du miền núi phía Bắc", "lao-cai", True, "Merged into Lào Cai", ("yen bai",)),

    # 14. Thái Nguyên = Thái Nguyên + Bắc Kạn
    ProvinceRecord("VN-TNG-OLD", "Thái Nguyên", "Thai Nguyen", "VN-TNG", "Thái Nguyên", "Thai Nguyen", "Trung du miền núi phía Bắc", "thai-nguyen", True, "Merged Thái Nguyên + Bắc Kạn -> Thái Nguyên", ("thai nguyen", "pho yen")),
    ProvinceRecord("VN-BK-OLD", "Bắc Kạn", "Bac Kan", "VN-TNG", "Thái Nguyên", "Thai Nguyen", "Trung du miền núi phía Bắc", "thai-nguyen", True, "Merged into Thái Nguyên", ("bac kan", "bac can")),

    # 15. Phú Thọ = Phú Thọ + Vĩnh Phúc + Hòa Bình
    ProvinceRecord("VN-PT-OLD", "Phú Thọ", "Phu Tho", "VN-PT", "Phú Thọ", "Phu Tho", "Trung du miền núi phía Bắc", "phu-tho", True, "Merged Phú Thọ + Vĩnh Phúc + Hòa Bình -> Phú Thọ", ("phu tho", "viet tri")),
    ProvinceRecord("VN-VP-OLD", "Vĩnh Phúc", "Vinh Phuc", "VN-PT", "Phú Thọ", "Phu Tho", "Trung du miền núi phía Bắc", "phu-tho", True, "Merged into Phú Thọ", ("vinh phuc", "vinh yen", "phuc yen")),
    ProvinceRecord("VN-HB-OLD", "Hòa Bình", "Hoa Binh", "VN-PT", "Phú Thọ", "Phu Tho", "Trung du miền núi phía Bắc", "phu-tho", True, "Merged into Phú Thọ", ("hoa binh",)),

    # 16. Bắc Ninh = Bắc Ninh + Bắc Giang
    ProvinceRecord("VN-BN-OLD", "Bắc Ninh", "Bac Ninh", "VN-BN", "Bắc Ninh", "Bac Ninh", "Đồng bằng sông Hồng", "bac-ninh", True, "Merged Bắc Ninh + Bắc Giang -> Bắc Ninh", ("bac ninh", "tu son", "yen phong", "que vo")),
    ProvinceRecord("VN-BG-OLD", "Bắc Giang", "Bac Giang", "VN-BN", "Bắc Ninh", "Bac Ninh", "Đồng bằng sông Hồng", "bac-ninh", True, "Merged into Bắc Ninh", ("bac giang", "viet yen")),

    # 17. Hưng Yên = Hưng Yên + Thái Bình
    ProvinceRecord("VN-HY-OLD", "Hưng Yên", "Hung Yen", "VN-HY", "Hưng Yên", "Hung Yen", "Đồng bằng sông Hồng", "hung-yen", True, "Merged Hưng Yên + Thái Bình -> Hưng Yên", ("hung yen", "my hao")),
    ProvinceRecord("VN-TB-OLD", "Thái Bình", "Thai Binh", "VN-HY", "Hưng Yên", "Hung Yen", "Đồng bằng sông Hồng", "hung-yen", True, "Merged into Hưng Yên", ("thai binh",)),

    # 18. Hải Phòng = Hải Phòng + Hải Dương
    ProvinceRecord("VN-HP-OLD", "Hải Phòng", "Hai Phong", "VN-HP", "Hải Phòng", "Hai Phong", "Đồng bằng sông Hồng", "hai-phong", True, "Merged Hải Phòng + Hải Dương -> Hải Phòng", ("hai phong", "haiphong", "tp hai phong", "thuy nguyen")),
    ProvinceRecord("VN-HD-OLD", "Hải Dương", "Hai Duong", "VN-HP", "Hải Phòng", "Hai Phong", "Đồng bằng sông Hồng", "hai-phong", True, "Merged into Hải Phòng", ("hai duong", "chi linh")),

    # 19. Ninh Bình = Ninh Bình + Hà Nam + Nam Định
    ProvinceRecord("VN-NB-OLD", "Ninh Bình", "Ninh Binh", "VN-NB", "Ninh Bình", "Ninh Binh", "Đồng bằng sông Hồng", "ninh-binh", True, "Merged Ninh Bình + Hà Nam + Nam Định -> Ninh Bình", ("ninh binh", "tam diep")),
    ProvinceRecord("VN-HNA-OLD", "Hà Nam", "Ha Nam", "VN-NB", "Ninh Bình", "Ninh Binh", "Đồng bằng sông Hồng", "ninh-binh", True, "Merged into Ninh Bình", ("ha nam", "phu ly")),
    ProvinceRecord("VN-ND-OLD", "Nam Định", "Nam Dinh", "VN-NB", "Ninh Bình", "Ninh Binh", "Đồng bằng sông Hồng", "ninh-binh", True, "Merged into Ninh Bình", ("nam dinh",)),

    # 20. Quảng Trị = Quảng Trị + Quảng Bình
    ProvinceRecord("VN-QT-OLD", "Quảng Trị", "Quang Tri", "VN-QT", "Quảng Trị", "Quang Tri", "Bắc Trung Bộ", "quang-tri", True, "Merged Quảng Trị + Quảng Bình -> Quảng Trị", ("quang tri", "dong ha")),
    ProvinceRecord("VN-QB-OLD", "Quảng Bình", "Quang Binh", "VN-QT", "Quảng Trị", "Quang Tri", "Bắc Trung Bộ", "quang-tri", True, "Merged into Quảng Trị", ("quang binh", "dong hoi")),

    # 21. Đà Nẵng = Đà Nẵng + Quảng Nam
    ProvinceRecord("VN-DAN-OLD", "Đà Nẵng", "Da Nang", "VN-DAN", "Đà Nẵng", "Da Nang", "Duyên hải Nam Trung Bộ", "da-nang", True, "Merged Đà Nẵng + Quảng Nam -> Đà Nẵng", ("da nang", "danang", "tp da nang")),
    ProvinceRecord("VN-QNA-OLD", "Quảng Nam", "Quang Nam", "VN-DAN", "Đà Nẵng", "Da Nang", "Duyên hải Nam Trung Bộ", "da-nang", True, "Merged into Đà Nẵng", ("quang nam", "tam ky", "hoi an", "chu lai")),

    # 22. Quảng Ngãi = Quảng Ngãi + Kon Tum
    ProvinceRecord("VN-QNG-OLD", "Quảng Ngãi", "Quang Ngai", "VN-QNG", "Quảng Ngãi", "Quang Ngai", "Duyên hải Nam Trung Bộ", "quang-ngai", True, "Merged Quảng Ngãi + Kon Tum -> Quảng Ngãi", ("quang ngai", "dung quat")),
    ProvinceRecord("VN-KT-OLD", "Kon Tum", "Kon Tum", "VN-QNG", "Quảng Ngãi", "Quang Ngai", "Duyên hải Nam Trung Bộ", "quang-ngai", True, "Merged into Quảng Ngãi", ("kon tum",)),

    # 23. Gia Lai = Gia Lai + Bình Định
    ProvinceRecord("VN-GL-OLD", "Gia Lai", "Gia Lai", "VN-GL", "Gia Lai", "Gia Lai", "Tây Nguyên", "gia-lai", True, "Merged Gia Lai + Bình Định -> Gia Lai", ("gia lai", "pleiku")),
    ProvinceRecord("VN-BD-OLD", "Bình Định", "Binh Dinh", "VN-GL", "Gia Lai", "Gia Lai", "Tây Nguyên", "gia-lai", True, "Merged into Gia Lai", ("binh dinh", "quy nhon")),

    # 24. Đắk Lắk = Đắk Lắk + Phú Yên
    ProvinceRecord("VN-DLAK-OLD", "Đắk Lắk", "Dak Lak", "VN-DLAK", "Đắk Lắk", "Dak Lak", "Tây Nguyên", "dak-lak", True, "Merged Đắk Lắk + Phú Yên -> Đắk Lắk", ("dak lak", "daklak", "buon ma thuot")),
    ProvinceRecord("VN-PY-OLD", "Phú Yên", "Phu Yen", "VN-DLAK", "Đắk Lắk", "Dak Lak", "Tây Nguyên", "dak-lak", True, "Merged into Đắk Lắk", ("phu yen", "tuy hoa")),

    # 25. Khánh Hòa = Khánh Hòa + Ninh Thuận
    ProvinceRecord("VN-KH-OLD", "Khánh Hòa", "Khanh Hoa", "VN-KH", "Khánh Hoà", "Khanh Hoa", "Duyên hải Nam Trung Bộ", "khanh-hoa", True, "Merged Khánh Hòa + Ninh Thuận -> Khánh Hòa", ("khanh hoa", "nha trang", "cam ranh")),
    ProvinceRecord("VN-NT-OLD", "Ninh Thuận", "Ninh Thuan", "VN-KH", "Khánh Hoà", "Khanh Hoa", "Duyên hải Nam Trung Bộ", "khanh-hoa", True, "Merged into Khánh Hòa", ("ninh thuan", "phan rang")),

    # 26. Lâm Đồng = Lâm Đồng + Đắk Nông + Bình Thuận
    ProvinceRecord("VN-LD-OLD", "Lâm Đồng", "Lam Dong", "VN-LD", "Lâm Đồng", "Lam Dong", "Tây Nguyên", "lam-dong", True, "Merged Lâm Đồng + Đắk Nông + Bình Thuận -> Lâm Đồng", ("lam dong", "da lat", "dalat", "bao loc")),
    ProvinceRecord("VN-DNO-OLD", "Đắk Nông", "Dak Nong", "VN-LD", "Lâm Đồng", "Lam Dong", "Tây Nguyên", "lam-dong", True, "Merged into Lâm Đồng", ("dak nong", "gia nghia")),
    ProvinceRecord("VN-BTH-OLD", "Bình Thuận", "Binh Thuan", "VN-LD", "Lâm Đồng", "Lam Dong", "Tây Nguyên", "lam-dong", True, "Merged into Lâm Đồng", ("binh thuan", "phan thiet")),

    # 27. Đồng Nai = Đồng Nai + Bình Phước
    ProvinceRecord("VN-DN-OLD", "Đồng Nai", "Dong Nai", "VN-DN", "Đồng Nai", "Dong Nai", "Đông Nam Bộ", "dong-nai", True, "Merged Đồng Nai + Bình Phước -> Đồng Nai", ("dong nai", "bien hoa", "long thanh", "nhon trach")),
    ProvinceRecord("VN-BP-OLD", "Bình Phước", "Binh Phuoc", "VN-DN", "Đồng Nai", "Dong Nai", "Đông Nam Bộ", "dong-nai", True, "Merged into Đồng Nai", ("binh phuoc", "dong xoai")),

    # 28. TP. Hồ Chí Minh = TP. Hồ Chí Minh + Bình Dương + Bà Rịa - Vũng Tàu
    ProvinceRecord("VN-HCM-OLD", "TP. Hồ Chí Minh", "Ho Chi Minh City", "VN-HCM", "TP. Hồ Chí Minh", "Ho Chi Minh City", "Đông Nam Bộ", "ho-chi-minh", True, "Merged TP.HCM + Bình Dương + Bà Rịa-Vũng Tàu", ("ho chi minh", "hcmc", "hcm", "tp hcm", "tp. hcm", "tphcm", "saigon", "sai gon", "thu duc", "quan 1", "quan mot", "quan 2", "quan hai", "quan 3", "quan 4", "quan 5", "quan 6", "quan 7", "quan 8", "quan 10", "quan 11", "quan 12", "tan binh", "quan tan binh", "binh thanh", "quan binh thanh", "go vap", "phu nhuan", "tan phu", "binh tan", "binh chanh", "nha be", "cu chi", "hoc mon")),
    ProvinceRecord("VN-BDU-OLD", "Bình Dương", "Binh Duong", "VN-HCM", "TP. Hồ Chí Minh", "Ho Chi Minh City", "Đông Nam Bộ", "ho-chi-minh", True, "Merged into TP. Hồ Chí Minh", ("binh duong", "thu dau mot", "di an", "thuan an", "ben cat", "tan uyen")),
    ProvinceRecord("VN-BRVT-OLD", "Bà Rịa - Vũng Tàu", "Ba Ria - Vung Tau", "VN-HCM", "TP. Hồ Chí Minh", "Ho Chi Minh City", "Đông Nam Bộ", "ho-chi-minh", True, "Merged into TP. Hồ Chí Minh", ("ba ria", "vung tau", "ba ria vung tau", "phu my")),

    # 29. Tây Ninh = Tây Ninh + Long An
    ProvinceRecord("VN-TN-OLD", "Tây Ninh", "Tay Ninh", "VN-TN", "Tây Ninh", "Tay Ninh", "Đông Nam Bộ", "tay-ninh", True, "Merged Tây Ninh + Long An -> Tây Ninh", ("tay ninh", "trang bang")),
    ProvinceRecord("VN-LA-OLD", "Long An", "Long An", "VN-TN", "Tây Ninh", "Tay Ninh", "Đông Nam Bộ", "tay-ninh", True, "Merged into Tây Ninh", ("long an", "tan an", "duc hoa", "ben luc")),

    # 30. Đồng Tháp = Đồng Tháp + Tiền Giang
    ProvinceRecord("VN-DTH-OLD", "Đồng Tháp", "Dong Thap", "VN-DTH", "Đồng Tháp", "Dong Thap", "ĐBSCL", "dong-thap", True, "Merged Đồng Tháp + Tiền Giang -> Đồng Tháp", ("dong thap", "cao lanh", "sa dec")),
    ProvinceRecord("VN-TG-OLD", "Tiền Giang", "Tien Giang", "VN-DTH", "Đồng Tháp", "Dong Thap", "ĐBSCL", "dong-thap", True, "Merged into Đồng Tháp", ("tien giang", "my tho")),

    # 31. Vĩnh Long = Vĩnh Long + Bến Tre + Trà Vinh
    ProvinceRecord("VN-VL-OLD", "Vĩnh Long", "Vinh Long", "VN-VL", "Vĩnh Long", "Vinh Long", "ĐBSCL", "vinh-long", True, "Merged Vĩnh Long + Bến Tre + Trà Vinh -> Vĩnh Long", ("vinh long",)),
    ProvinceRecord("VN-BTR-OLD", "Bến Tre", "Ben Tre", "VN-VL", "Vĩnh Long", "Vinh Long", "ĐBSCL", "vinh-long", True, "Merged into Vĩnh Long", ("ben tre",)),
    ProvinceRecord("VN-TV-OLD", "Trà Vinh", "Tra Vinh", "VN-VL", "Vĩnh Long", "Vinh Long", "ĐBSCL", "vinh-long", True, "Merged into Vĩnh Long", ("tra vinh",)),

    # 32. An Giang = An Giang + Kiên Giang
    ProvinceRecord("VN-AG-OLD", "An Giang", "An Giang", "VN-AG", "An Giang", "An Giang", "ĐBSCL", "an-giang", True, "Merged An Giang + Kiên Giang -> An Giang", ("an giang", "long xuyen", "chau doc")),
    ProvinceRecord("VN-KG-OLD", "Kiên Giang", "Kien Giang", "VN-AG", "An Giang", "An Giang", "ĐBSCL", "an-giang", True, "Merged into An Giang", ("kien giang", "rach gia", "phu quoc")),

    # 33. Cần Thơ = Cần Thơ + Hậu Giang + Sóc Trăng
    ProvinceRecord("VN-CT-OLD", "Cần Thơ", "Can Tho", "VN-CT", "Cần Thơ", "Can Tho", "ĐBSCL", "can-tho", True, "Merged Cần Thơ + Hậu Giang + Sóc Trăng -> Cần Thơ", ("can tho", "tp can tho")),
    ProvinceRecord("VN-HGI-OLD", "Hậu Giang", "Hau Giang", "VN-CT", "Cần Thơ", "Can Tho", "ĐBSCL", "can-tho", True, "Merged into Cần Thơ", ("hau giang", "vi thanh")),
    ProvinceRecord("VN-ST-OLD", "Sóc Trăng", "Soc Trang", "VN-CT", "Cần Thơ", "Can Tho", "ĐBSCL", "can-tho", True, "Merged into Cần Thơ", ("soc trang",)),

    # 34. Cà Mau = Cà Mau + Bạc Liêu
    ProvinceRecord("VN-CMU-OLD", "Cà Mau", "Ca Mau", "VN-CMU", "Cà Mau", "Ca Mau", "ĐBSCL", "ca-mau", True, "Merged Cà Mau + Bạc Liêu -> Cà Mau", ("ca mau",)),
    ProvinceRecord("VN-BL-OLD", "Bạc Liêu", "Bac Lieu", "VN-CMU", "Cà Mau", "Ca Mau", "ĐBSCL", "ca-mau", True, "Merged into Cà Mau", ("bac lieu",)),
)


def strip_vietnamese_accents(text: str) -> str:
    """Normalize Vietnamese diacritics to plain ASCII lowercase for matching."""
    if not text:
        return ""
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    ascii_str = re.sub(r"[^a-zA-Z0-9\s]", " ", ascii_str).lower()
    return " ".join(ascii_str.split())


def _build_lookup() -> List[Tuple[str, ProvinceRecord]]:
    pairs: List[Tuple[str, ProvinceRecord]] = []
    for rec in PROVINCES_63_TO_34:
        keys = {
            strip_vietnamese_accents(rec.historical_name_vi),
            strip_vietnamese_accents(rec.historical_name_en),
            *(strip_vietnamese_accents(a) for a in rec.aliases),
        }
        for k in keys:
            if k:
                pairs.append((k, rec))
    # Sort longest match first so "ba ria vung tau" matches before "vung tau" or "hcm"
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    return pairs


_ALIAS_INDEX: List[Tuple[str, ProvinceRecord]] = _build_lookup()
_CURRENT_MAP: Dict[str, List[ProvinceRecord]] = {}
for _rec in PROVINCES_63_TO_34:
    _CURRENT_MAP.setdefault(_rec.current_code, []).append(_rec)


def resolve_province(raw_location: Optional[str]) -> Dict[str, Optional[str]]:
    """Resolve raw location string to both historical and current Vietnamese province names."""
    if not raw_location:
        return {
            "historical_province": None,
            "current_province": None,
            "province_code": None,
            "province_city": None,
        }
    norm = strip_vietnamese_accents(raw_location)
    padded = f" {norm} "
    for alias, rec in _ALIAS_INDEX:
        if f" {alias} " in padded or norm == alias:
            return {
                "historical_province": rec.historical_name_vi,
                "current_province": rec.current_name_vi,
                "province_code": rec.current_code,
                "province_city": rec.current_name_vi,
            }
    return {
        "historical_province": None,
        "current_province": None,
        "province_code": None,
        "province_city": raw_location.strip(),
    }


def get_all_34_current_provinces() -> List[Dict[str, str]]:
    """Return unique list of the 34 current Vietnamese administrative units."""
    seen = {}
    for rec in PROVINCES_63_TO_34:
        if rec.current_code not in seen:
            seen[rec.current_code] = {
                "code": rec.current_code,
                "name_vi": rec.current_name_vi,
                "name_en": rec.current_name_en,
                "region": rec.region,
                "slug": rec.slug,
            }
    return list(seen.values())
