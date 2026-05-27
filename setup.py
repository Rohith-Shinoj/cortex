from setuptools import setup, find_packages

setup(
    name="cortex-soul",
    version="0.1.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "tree-sitter>=0.21.0",
        "tree-sitter-python",
        "pathspec",
        "watchdog",
        "PyYAML",
        "click",
        "pyperclip",
    ],
    entry_points={
        "console_scripts": [
            "cortex=cortex.cli:cli",
        ],
    },
    python_requires=">=3.10",
)
