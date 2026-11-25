from contextlib import closing

import click

from .seed import seed_demo_data
from .services import Services


def make_services(app, conn):
    return Services(conn, app.extensions["clock"], app.extensions["gateway"], app.config)


def register_cli(app):
    @app.cli.command("seed")
    def seed_command():
        """Load demo routes, users and payments into an empty database."""
        db = app.extensions["db"]
        if not db.is_empty():
            click.echo("Database already has data - delete instance/transport.db to start fresh.")
            return
        seed_demo_data(app)
        click.echo("Demo data loaded.")

    @app.cli.command("backup")
    @click.option("--keep", default=14, help="how many old backups to keep")
    def backup_command(keep):
        """Copy the live database to backups/ (safe while the server is running)."""
        import sqlite3
        from datetime import datetime
        from pathlib import Path

        folder = Path(app.config["DATABASE"]).parent.parent / "backups"
        folder.mkdir(exist_ok=True)
        target = folder / f"transport-{datetime.now():%Y%m%d-%H%M%S}.db"
        with closing(app.extensions["db"].connect()) as src, closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
        old = sorted(folder.glob("transport-*.db"))[:-keep]
        for f in old:
            f.unlink()
        click.echo(f"Backup written to {target} ({len(old)} old backup(s) removed)")

    @app.cli.command("reconcile")
    def reconcile_command():
        """Ask the gateway about every payment stuck in 'processing'."""
        with closing(app.extensions["db"].connect()) as conn:
            changed = make_services(app, conn).payments.reconcile_all()
        click.echo(f"{changed} payment(s) updated.")
