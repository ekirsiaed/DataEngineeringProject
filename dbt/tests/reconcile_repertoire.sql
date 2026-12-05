with source as (
 select reporting_year,count(*) n,sum(performance_count) p,sum(attendance) a,
 sum(online_attendance) o,sum(ticket_revenue_eur) revenue from {{ ref('stg_repertoire') }} group by 1
), warehouse as (
 select year_key,count(*) n,sum(performance_count) p,sum(attendance) a,
 sum(online_attendance) o,sum(ticket_revenue_eur) revenue from {{ ref('fact_repertoire') }} group by 1
)
select coalesce(s.reporting_year,w.year_key) as year from source s full join warehouse w
 on s.reporting_year=w.year_key where (s.n,s.p,s.a,s.o,s.revenue) is distinct from (w.n,w.p,w.a,w.o,w.revenue)
