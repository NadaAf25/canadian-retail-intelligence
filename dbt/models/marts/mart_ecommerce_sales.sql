{{ config(materialized='table') }}
-- Canada e-commerce and its share of total retail sales (same adjustment).
select * from {{ ref('int_ecommerce_share') }}