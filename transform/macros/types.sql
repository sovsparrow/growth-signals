{# Casting helpers shared by every brand mapping, so the contract types are spelled once. #}

{% macro money(expr) -%}
  {#- Excel and CSV numbers often arrive as float text ('2.5499999999999998').
      Round to 4 places through a string so the decimal is exact. -#}
  toDecimal64(toString(round(toFloat64({{ expr }}), 4)), 4)
{%- endmacro %}

{% macro money_or_zero(expr) -%}
  toDecimal64(toString(round(toFloat64OrZero(toString({{ expr }})), 4)), 4)
{%- endmacro %}

{% macro local_to_utc(text_expr, tz) -%}
  {#- A wall-clock time in the source's timezone, as text, to UTC. -#}
  toTimeZone(parseDateTime64BestEffort({{ text_expr }}, 3, '{{ tz }}'), 'UTC')
{%- endmacro %}

{% macro excel_serial_to_utc(expr, tz) -%}
  {#- Excel stores datetimes as days since 1899-12-30. 25569 is 1970-01-01.
      Round to the minute: the float carries noise in the last digits. -#}
  {{ local_to_utc("formatDateTime(toDateTime(toInt64(round((toFloat64(" ~ expr ~ ") - 25569) * 1440) * 60), 'UTC'), '%Y-%m-%d %H:%i:%S')", tz) }}
{%- endmacro %}
