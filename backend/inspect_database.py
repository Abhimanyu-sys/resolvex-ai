
import json

from sqlalchemy import inspect

from app.database.session import engine
from app.models import *


def main():
    inspector = inspect(engine)

    result = {
        "database": str(engine.url).split("@")[-1],
        "tables": {}
    }

    for table_name in inspector.get_table_names():
        result["tables"][table_name] = {
            "columns": [
                {
                    "name": column["name"],
                    "type": str(column["type"]),
                    "nullable": column["nullable"],
                    "primary_key": column["primary_key"]
                }
                for column in inspector.get_columns(table_name)
            ],
            "foreign_keys": inspector.get_foreign_keys(table_name),
            "indexes": inspector.get_indexes(table_name),
            "unique_constraints": inspector.get_unique_constraints(table_name)
        }

    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
