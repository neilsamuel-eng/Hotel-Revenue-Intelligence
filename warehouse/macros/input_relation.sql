{% macro input_relation(name, path) %}
{% if target.type == 'duckdb' %}
read_parquet('{{ env_var("HOTEL_DATA_DIR", "data/local") }}/{{ path }}')
{% else %}
{{ source('ingested', name) }}
{% endif %}
{% endmacro %}

