"""
Data Generation Module

Generates realistic synthetic SaaS data for the analytics platform.
"""

from data_generation.config import GenerationConfig
from data_generation.generate_saas_data import SaaSDataGenerator

__all__ = ["GenerationConfig", "SaaSDataGenerator"]
