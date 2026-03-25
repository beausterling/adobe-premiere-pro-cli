from setuptools import setup, find_namespace_packages

setup(
    name="cli-anything-premiere-pro",
    version="0.1.0",
    description="CLI-Anything harness for Adobe Premiere Pro",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    python_requires=">=3.9",
    install_requires=["click>=8.0"],
    entry_points={
        "console_scripts": [
            "cli-anything-premiere-pro=cli_anything.premiere_pro.premiere_pro_cli:cli",
            "ppro=cli_anything.premiere_pro.premiere_pro_cli:cli",
        ],
    },
)
