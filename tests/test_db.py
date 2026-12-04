import mysql.connector

from db import DbSettings, MySqlDatabase, friendly_error


def test_settings_defaults_and_describe():
    settings = DbSettings.from_env({"DB_PASSWORD": "secret"})
    assert (settings.host, settings.port, settings.user, settings.database) == (
        "127.0.0.1", 3306, "root", "mealkit"
    )
    assert "secret" not in settings.describe()


def test_friendly_errors():
    settings = DbSettings.from_env({})
    assert "Is the MySQL server running?" in friendly_error(
        mysql.connector.Error(errno=2003, msg="x"), settings
    )
    assert "user name or password" in friendly_error(
        mysql.connector.Error(errno=1045, msg="x"), settings
    )
    assert "'mealkit' doesn't exist yet" in friendly_error(
        mysql.connector.Error(errno=1049, msg="x"), settings
    )


def test_status_when_server_unreachable():
    # Nothing listens on port 1, so the connection is refused straight away.
    settings = DbSettings("127.0.0.1", 1, "root", "", "mealkit")
    status = MySqlDatabase(settings).status()
    assert not status.ok and "Is the MySQL server running?" in status.message
