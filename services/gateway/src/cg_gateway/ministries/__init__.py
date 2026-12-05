"""Adapters for the ministry systems.

The gateway is the only service that talks to ministry systems, and these modules are the only
gateway code that knows their APIs. Today every ministry is a sandbox; moving a ministry to its
real API means replacing its module here, with the same functions.
"""
