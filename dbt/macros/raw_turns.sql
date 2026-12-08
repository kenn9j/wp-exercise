{# raw_turns_source: real (default, fails loudly when main.raw_turns is missing) | fixtures (opt-in). #}
{% macro using_fixtures() %}
    {% set mode = var('raw_turns_source', 'real') %}
    {% if mode == 'fixtures' %}{{ return(true) }}{% endif %}
    {% if mode == 'real' %}{{ return(false) }}{% endif %}
    {{ exceptions.raise_compiler_error("raw_turns_source must be 'real' or 'fixtures', got '" ~ mode ~ "'") }}
{% endmacro %}

{# The relation holding raw turns. Both ref and source are always called so the DAG is stable. #}
{% macro using_raw_turns() %}
    {% set fixture = ref('raw_turns') %}
    {% set real = source('ingest', 'raw_turns') %}
    {% if using_fixtures() %}{{ return(fixture) }}{% endif %}
    {% if execute %}
        {% set rel = adapter.get_relation(database=target.database, schema=real.schema, identifier=real.identifier) %}
        {% if rel is none %}
            {{ exceptions.raise_compiler_error(
                "Source table " ~ real ~ " does not exist in WP_DB='" ~ env_var('WP_DB', '(default)') ~ "'. "
                ~ "Run ingest first, check WP_DB, or build from the contract fixtures with "
                ~ "--vars '{raw_turns_source: fixtures}'.") }}
        {% endif %}
    {% endif %}
    {{ return(real) }}
{% endmacro %}

{# README rule 5 match: lowercased text contains the (escaped) keyword as a whole word/phrase.
   Boundaries are Unicode-aware to equal Python re's \b: neighbours must not be letter/digit/_. #}
{% macro keyword_match(text_expr, keyword_expr) %}
regexp_matches(
    lower({{ text_expr }}),
    '(?:^|[^\p{L}\p{N}_])'
        || regexp_replace({{ keyword_expr }}, '([.^$*+?()\[\]{}|\\])', '\\\1', 'g')
        || '(?:$|[^\p{L}\p{N}_])')
{% endmacro %}

{% macro expected_json_path() %}{{ flags.PROJECT_DIR or '.' }}/../src/contract/fixtures/expected.json{% endmacro %}

{% macro fmt_ts(col) %}strftime({{ col }}, '%Y-%m-%dT%H:%M:%SZ'){% endmacro %}
