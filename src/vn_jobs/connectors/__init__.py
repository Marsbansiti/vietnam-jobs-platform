"""Registry returning instantiated connectors for all 28 portals + company career pages."""

from __future__ import annotations

from typing import Dict

from vn_jobs.config import Settings
from vn_jobs.connectors.base import BasePortalConnector
from vn_jobs.connectors.company_careers import CompanyCareerPagesConnector
from vn_jobs.connectors.careerviet import CareerVietConnector
from vn_jobs.connectors.glints import GlintsConnector
from vn_jobs.connectors.html_portals import (
    GenericHtmlPortalConnector,
    OneTwoThreeJobConnector,
    PartnerGatedPortalConnector,
)
from vn_jobs.connectors.jobspy_vn import JobSpyVietnamConnector, JoobleApiConnector
from vn_jobs.connectors.topdev import TopDevConnector
from vn_jobs.connectors.vietnamworks import VietnamWorksConnector
from vn_jobs.http_client import RateLimitedHttpClient


def build_connector_registry(settings: Settings, http_client: RateLimitedHttpClient) -> Dict[str, BasePortalConnector]:
    """Instantiate all 29 configured job source connectors cleanly."""
    return {
        "vietnamworks": VietnamWorksConnector(settings, http_client),
        "topdev": TopDevConnector(settings, http_client),
        "glints": GlintsConnector(settings, http_client),
        "careerviet": CareerVietConnector(settings, http_client),
        "123job": OneTwoThreeJobConnector(settings, http_client),
        "indeed_vn": JobSpyVietnamConnector(settings, http_client, site_name="indeed", source_id="indeed_vn", source_name="Indeed Vietnam"),
        "linkedin_jobs": JobSpyVietnamConnector(settings, http_client, site_name="linkedin", source_id="linkedin_jobs", source_name="LinkedIn Jobs"),
        "jooble": JoobleApiConnector(settings, http_client),
        "company_career_pages": CompanyCareerPagesConnector(settings, http_client),
        "vieclam24h": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="vieclam24h",
            source_name="Vieclam24h",
            search_urls=["https://vieclam24h.vn/viec-lam-hanh-chinh-thu-ky-o1.html", "https://vieclam24h.vn/viec-lam-ke-toan-kiem-toan-o15.html"],
            link_patterns=("/viec-lam-", "/chi-tiet-"),
            base_url="https://vieclam24h.vn",
        ),
        "careerlink": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="careerlink",
            source_name="CareerLink",
            search_urls=["https://www.careerlink.vn/vieclam/list?keyword={query}"],
            link_patterns=("/tim-viec-lam/", "/viec-lam/"),
            base_url="https://www.careerlink.vn",
        ),
        "viecngay": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="viecngay",
            source_name="ViecNgay",
            search_urls=["https://www.viecngay.vn/tim-viec-lam-hanh-chinh-nhan-su", "https://www.viecngay.vn/tim-viec-lam-ke-toan-kiem-toan"],
            link_patterns=("/viec-lam-", "/tuyen-dung-"),
            base_url="https://www.viecngay.vn",
        ),
        "ybox": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="ybox",
            source_name="Ybox",
            search_urls=["https://ybox.vn/tuyen-dung"],
            link_patterns=("/tuyen-dung/",),
            base_url="https://ybox.vn",
        ),
        "hoteljob": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="hoteljob",
            source_name="Hoteljob",
            search_urls=["https://www.hoteljob.vn/tim-viec?keyword={query}"],
            link_patterns=("/viec-lam/",),
            base_url="https://www.hoteljob.vn",
        ),
        "cake": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="cake",
            source_name="Cake",
            search_urls=["https://www.cake.me/jobs?location_list%5B0%5D=Vietnam&q={query}"],
            link_patterns=("/jobs/", "/companies/"),
            base_url="https://www.cake.me",
        ),
        "joboko": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="joboko",
            source_name="Joboko",
            search_urls=["https://vn.joboko.com/viec-lam?q={query}"],
            link_patterns=("/viec-lam-", "/viec-lam/"),
            base_url="https://vn.joboko.com",
        ),
        "hrchannels": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="hrchannels",
            source_name="HRchannels",
            search_urls=["https://www.hrchannels.com/tim-viec-lam.html"],
            link_patterns=("/chi-tiet-viec-lam", "/job"),
            base_url="https://www.hrchannels.com",
        ),
        "navigos_search": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="navigos_search",
            source_name="Navigos Search",
            search_urls=["https://www.navigossearch.com/jobs"],
            link_patterns=("/job/", "/jobs/"),
            base_url="https://www.navigossearch.com",
        ),
        "tuoitre_vieclam": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="tuoitre_vieclam",
            source_name="Tuổi Trẻ Việc Làm",
            search_urls=["https://vieclam.tuoitre.vn/viec-lam"],
            link_patterns=("/viec-lam/",),
            base_url="https://vieclam.tuoitre.vn",
        ),
        "careerjet": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="careerjet",
            source_name="CareerJet",
            search_urls=["https://www.careerjet.vn/viec-lam-{query}.html"],
            link_patterns=("/job/", "/jobad/"),
            base_url="https://www.careerjet.vn",
        ),
        "devwork": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="devwork",
            source_name="Devwork",
            search_urls=["https://devwork.vn/viec-lam"],
            link_patterns=("/viec-lam/",),
            base_url="https://devwork.vn",
        ),
        "viblo_jobs": GenericHtmlPortalConnector(
            settings,
            http_client,
            source_id="viblo_jobs",
            source_name="Viblo Jobs",
            search_urls=["https://jobs.viblo.asia/jobs"],
            link_patterns=("/jobs/",),
            base_url="https://jobs.viblo.asia",
        ),
        # Portals gated by WAF/Cloudflare or requiring official partner APIs
        "topcv": PartnerGatedPortalConnector(settings, http_client, source_id="topcv", source_name="TopCV", probe_url="https://www.topcv.vn/tim-viec-lam-ke-toan"),
        "itviec": PartnerGatedPortalConnector(settings, http_client, source_id="itviec", source_name="ITviec", probe_url="https://itviec.com/it-jobs/data-analyst"),
        "jobsgo": PartnerGatedPortalConnector(settings, http_client, source_id="jobsgo", source_name="JobsGO", probe_url="https://jobsgo.vn/viec-lam.html"),
        "timviec365": PartnerGatedPortalConnector(settings, http_client, source_id="timviec365", source_name="Timviec365", probe_url="https://timviec365.vn/tim-viec-lam.html"),
        "mywork": PartnerGatedPortalConnector(settings, http_client, source_id="mywork", source_name="MyWork", probe_url="https://mywork.com.vn/tuyen-dung"),
        "timviecnhanh": PartnerGatedPortalConnector(settings, http_client, source_id="timviecnhanh", source_name="Timviecnhanh", probe_url="https://timviecnhanh.com/vieclam/timkiem"),
        "jobstreet": PartnerGatedPortalConnector(settings, http_client, source_id="jobstreet", source_name="JobStreet", probe_url="https://www.jobstreet.vn/jobs"),
    }
