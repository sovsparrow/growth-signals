{% test unique_key(model, columns) %}
-- A composite key is unique.
select {{ columns | join(', ') }}, count() as n
from {{ model }}
group by {{ columns | join(', ') }}
having n > 1
{% endtest %}
