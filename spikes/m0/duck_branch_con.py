import duckdb


def con(branch):
    c = duckdb.connect()
    c.sql("INSTALL iceberg; LOAD iceberg; INSTALL httpfs; LOAD httpfs;")
    c.sql("SET iceberg_use_metadata_log = false")  # Nessie writes no metadata-log; one writer per branch
    c.sql("""CREATE SECRET lake (TYPE s3, KEY_ID 'runner-dev', SECRET 'runner-dev-secret', REGION 'us-east-1',
             ENDPOINT '127.0.0.1:8333', URL_STYLE 'path', USE_SSL false)""")
    c.sql(f"""ATTACH '' AS lake (TYPE iceberg, ENDPOINT 'http://127.0.0.1:19120/iceberg/{branch}',
              AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none')""")
    return c
