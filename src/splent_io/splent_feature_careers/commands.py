"""
CLI commands contributed by splent_feature_careers.

These commands are auto-discovered by the framework and exposed in the
SPLENT CLI under the ``feature:careers`` group.

Usage::

    splent feature:careers hello
"""

import click


@click.command("hello")
def hello():
    """Example command, replace it with your own."""
    click.echo("  Hello from splent_feature_careers!")


cli_commands = [hello]
