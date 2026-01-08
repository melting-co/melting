-- Test script for Engaged Contacts feature
-- Run this against your dev database to set up test data
--
-- Usage: psql -d melting_db -f scripts/test_engaged_contacts.sql

-- First, let's see what we have to work with
\echo '=== Finding test user and their tracked companies ==='

-- Get the test user
SELECT id, email, first_name FROM users WHERE email LIKE '%test%' OR email LIKE '%davis%' LIMIT 5;

-- Get companies the user is tracking
\echo ''
\echo '=== Companies being tracked by users ==='
SELECT
    uc.user_id,
    u.email,
    c.id as company_id,
    c.name as company_name
FROM user_companies uc
JOIN users u ON uc.user_id = u.id
JOIN companies c ON uc.company_id = c.id
WHERE uc.is_tracked = true
LIMIT 10;

-- Get existing contacts for tracked companies
\echo ''
\echo '=== Existing contacts for tracked companies ==='
SELECT
    ct.id as contact_id,
    ct.first_name,
    ct.last_name,
    ct.email,
    ct.title,
    ct.company_id,
    c.name as company_name
FROM contacts ct
JOIN companies c ON ct.company_id = c.id
JOIN user_companies uc ON c.id = uc.company_id AND uc.is_tracked = true
LIMIT 10;

-- Check existing contact relationships
\echo ''
\echo '=== Existing contact relationships ==='
SELECT
    cr.id,
    cr.user_id,
    cr.contact_id,
    cr.is_engaged,
    cr.engaged_at,
    cr.is_starred,
    ct.first_name,
    ct.last_name
FROM contact_relationships cr
JOIN contacts ct ON cr.contact_id = ct.id
LIMIT 10;

\echo ''
\echo '=== To create test engaged contacts, run the commands below ==='
\echo '=== Replace the UUIDs with actual values from above ==='
\echo ''
\echo 'Example commands:'
\echo ''
\echo '-- Mark an existing contact as engaged:'
\echo 'INSERT INTO contact_relationships (user_id, contact_id, is_engaged, engaged_at, created_at, updated_at)'
\echo 'VALUES ('
\echo '  ''<user_id>'','
\echo '  ''<contact_id>'','
\echo '  true,'
\echo '  NOW() - INTERVAL ''2 hours'','
\echo '  NOW(),'
\echo '  NOW()'
\echo ')'
\echo 'ON CONFLICT (user_id, contact_id) DO UPDATE SET'
\echo '  is_engaged = true,'
\echo '  engaged_at = NOW() - INTERVAL ''2 hours'','
\echo '  updated_at = NOW();'
