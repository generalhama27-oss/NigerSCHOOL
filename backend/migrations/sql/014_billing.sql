ALTER TABLE fee_structures ADD UNIQUE(id, establishment_id);
ALTER TABLE invoices ADD COLUMN installment_id uuid,
 ADD FOREIGN KEY(installment_id,establishment_id) REFERENCES fee_structures(id,establishment_id),
 ADD UNIQUE(student_id,installment_id);
CREATE INDEX cash_dates ON payments(establishment_id,paid_at);

CREATE VIEW billing_documents WITH (security_invoker=true) AS
SELECT i.id,i.establishment_id school_id,i.student_id child_id,a.name school_name,
 s.first_name,s.last_name,s.matricule,y.label AS year,i.invoice_number,i.total_amount,
 i.issued_at,i.due_date,
 (SELECT string_agg(description, ', ') FROM invoice_lines WHERE invoice_id=i.id) AS label,
 i.total_amount-coalesce(sum(p.amount),0) AS balance,
 coalesce(jsonb_agg(jsonb_build_object('id',p.id,'number',p.receipt_number,
 'amount',p.amount,'date',p.paid_at AT TIME ZONE 'Africa/Niamey')
 ORDER BY p.paid_at) FILTER (WHERE p.id IS NOT NULL),'[]') AS receipts
FROM invoices i JOIN establishments a ON a.id=i.establishment_id
JOIN students s ON s.id=i.student_id JOIN academic_years y ON y.id=i.academic_year_id
LEFT JOIN payments p ON p.invoice_id=i.id AND p.status='confirmed'
WHERE i.currency='XOF' AND i.status NOT IN ('draft','cancelled')
GROUP BY i.id,a.id,s.id,y.id;
GRANT SELECT ON billing_documents TO ns_app;

CREATE FUNCTION family_billing() RETURNS SETOF billing_documents
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT d.* FROM billing_documents d JOIN establishment_settings es ON es.establishment_id=d.school_id
 WHERE (es.settings->'configuration'->'modules') ? 'finance'
 AND EXISTS (SELECT FROM family_roster() f WHERE f.school_id=d.school_id AND f.child_id=d.child_id)
 ORDER BY d.due_date,d.issued_at
$$;
REVOKE ALL ON FUNCTION family_billing() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION family_billing() TO ns_app;
