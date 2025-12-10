"""package wheel."""
from setuptools import find_packages, setup


def get_requirements():
    """Read library version from requirements.txt"""
    try:
        with open('requirements.txt', 'r', encoding='utf-8') as f:
            return [line.strip()
                    for line in f.readlines()
                    if line.strip() and not line.startswith('#')]
    except FileNotFoundError:
        print("Warning: requirements.txt not found.")
        return []

setup(
    name='kgstand',
    use_scm_version=True,
    setup_requires=['setuptools-scm'],
    packages=find_packages(),
    include_package_data=True,
    package_data={
        "json_package": ["kgstand/schema/*.json"],
    },
    install_requires=get_requirements(),
    description='A platform of test software framework'
)
