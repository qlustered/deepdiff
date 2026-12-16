#!/usr/bin/env python
"""
Build the docs twice: once as "current" and once as the release version from pyproject.toml.

Create a .env file in this folder that has BUILD_PATH defined, otherwise _build will be used.
Then run ./buildme.py
Each version is built into BUILD_PATH/<version>, which is removed and recreated.
"""
import os
import sys
import shutil
import tomllib
from dotenv import load_dotenv
from sphinx.cmd.build import main as sphinx_main

CACHE_PATH = '/tmp/sphinx_doctree'
DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
PYPROJECT_PATH = os.path.join(DOCS_DIR, '..', 'pyproject.toml')


def get_release_version():
    with open(PYPROJECT_PATH, 'rb') as f:
        return tomllib.load(f)['project']['version']


def delete_dir_contents(directory):
    if os.path.exists(directory):
        shutil.rmtree(directory)


def build(build_root, doc_version):
    build_path = os.path.join(build_root, doc_version)
    # conf.py reads DOC_VERSION to set html_baseurl.
    os.environ['DOC_VERSION'] = doc_version
    os.makedirs(build_root, exist_ok=True)
    delete_dir_contents(build_path)
    delete_dir_contents(CACHE_PATH)  # Disable this for faster build time but it might not properly invalidate the cache
    print(f'Building docs for {doc_version} into {build_path}')
    return sphinx_main(['-b', 'html', '-d', CACHE_PATH, DOCS_DIR, build_path])


if __name__ == "__main__":
    load_dotenv(os.path.join(DOCS_DIR, '.env'), override=True)
    build_root = os.environ.get('BUILD_PATH', os.path.join(DOCS_DIR, '_build'))
    for doc_version in ('current', get_release_version()):
        exit_code = build(build_root, doc_version)
        if exit_code:
            sys.exit(exit_code)
