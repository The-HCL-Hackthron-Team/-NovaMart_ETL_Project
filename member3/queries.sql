USE NovaMart_ETL_DB;
-- latest run that actually loaded rows
SET @run := (SELECT run_id FROM etl_run_log WHERE loaded_count > 0 ORDER BY start_time DESC LIMIT 1);
-- 1. Orders and net sales for a run
SELECT COUNT(*) orders, SUM(net_sales) net_sales FROM sales WHERE run_id=@run;
-- 2. Daily net sales
SELECT order_date, SUM(net_sales) FROM sales GROUP BY order_date ORDER BY order_date;
-- 3. Sales by store and region
SELECT t.store_name, t.region, SUM(s.net_sales) FROM sales s JOIN stores t USING(store_id)
 GROUP BY t.store_id, t.store_name, t.region;
-- 4. Sales by category
SELECT p.category, SUM(s.net_sales) FROM sales s JOIN products p USING(product_id) GROUP BY p.category;
-- 5. Top five products
SELECT p.product_name, SUM(s.net_sales) total FROM sales s JOIN products p USING(product_id)
 GROUP BY p.product_id, p.product_name ORDER BY total DESC LIMIT 5;
-- 6. Missing references
SELECT s.order_id FROM sales s LEFT JOIN customers c ON s.customer_id=c.customer_id
 LEFT JOIN products p ON s.product_id=p.product_id LEFT JOIN stores t ON s.store_id=t.store_id
 WHERE c.customer_id IS NULL OR p.product_id IS NULL OR t.store_id IS NULL;
-- 7. Duplicate order IDs
SELECT order_id, COUNT(*) FROM sales GROUP BY order_id HAVING COUNT(*)>1;
-- 8. Rejections by reason
SELECT rejection_reason, COUNT(*) FROM rejected_records GROUP BY rejection_reason;
-- 9. Runs by status
SELECT status, COUNT(*) FROM etl_run_log GROUP BY status;
-- 10. Counts per run
SELECT run_id, source_count, valid_count, rejected_count, loaded_count, skipped_count FROM etl_run_log;
