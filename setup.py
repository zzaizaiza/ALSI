"""ALSI — setup.py"""

from setuptools import find_packages, setup

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="alsi",
    version="1.0.0",
    description="Anime Lossless Slicer & Integrator — 动画无损场景提取与合集工具",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="ALSI Team",
    python_requires=">=3.10",
    packages=find_packages(exclude=["harness", "harness.*"]),
    install_requires=[
        "pyyaml>=6.0",
        "typer>=0.12",
        "py7zr>=0.22",
    ],
    extras_require={
        "dev": [
            "pytest>=8.0",
            "pytest-asyncio>=0.24",
        ],
        "api": [
            "fastapi>=0.110",
            "uvicorn>=0.29",
        ],
    },
    entry_points={
        "console_scripts": [
            "alsi=alsi.main:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Multimedia :: Video",
    ],
)
