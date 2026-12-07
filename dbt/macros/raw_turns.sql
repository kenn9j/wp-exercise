{# True when models should read the contract fixtures seed instead of ingest's raw_turns. #}
{% macro using_fixtures() %}
    {% set mode = var('raw_turns_source', 'auto') %}
    {% if mode == 'fixtures' %}{{ return(true) }}{% endif %}
    {% if mode == 'real' %}{{ return(false) }}{% endif %}
    {% if not execute %}{{ return(false) }}{% endif %}
    {% set rel = adapter.get_relation(database=target.database, schema='main', identifier='raw_turns') %}
    {{ return(rel is none) }}
{% endmacro %}

{# The relation holding raw turns. Both ref and source are always called so the DAG is stable. #}
{% macro using_raw_turns() %}
    {% set fixture = ref('raw_turns') %}
    {% set real = source('ingest', 'raw_turns') %}
    {{ return(fixture if using_fixtures() else real) }}
{% endmacro %}

{% macro expected_json_path() %}{{ flags.PROJECT_DIR or '.' }}/../src/contract/fixtures/expected.json{% endmacro %}

{% macro fmt_ts(col) %}strftime({{ col }}, '%Y-%m-%dT%H:%M:%SZ'){% endmacro %}
