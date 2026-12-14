-- SmartHomeHub  |  Reporting menu queries
USE smarthomehub;

-- R1. Total number of events per device category per month
SELECT d.Category,
       DATE_FORMAT(e.TimeStamp, '%Y-%m') AS Month,
       COUNT(*)                          AS TotalEvents
FROM EVENT e
JOIN DEVICE d ON d.DID = e.DID
GROUP BY d.Category, DATE_FORMAT(e.TimeStamp, '%Y-%m')
ORDER BY Month, d.Category;

-- R2. Average number of readings per device (devices with 0 readings count as 0)
SELECT ROUND(AVG(cnt), 2) AS AvgReadingsPerDevice
FROM (SELECT d.DID, COUNT(r.ReadID) AS cnt
      FROM DEVICE d
      LEFT JOIN READING r ON r.DID = d.DID
      GROUP BY d.DID) AS per_device;

-- R3. Top 10 devices generating the most events
SELECT d.DID, d.DevName, d.Category, COUNT(*) AS EventCount
FROM DEVICE d
JOIN EVENT e ON e.DID = d.DID
GROUP BY d.DID, d.DevName, d.Category
ORDER BY EventCount DESC, d.DID
LIMIT 10;

-- R4. Customers with the highest monthly cost
--     (each hub subscribes to one plan, so a customer pays the sum over their hubs)
SELECT c.CID, c.Name,
       COUNT(h.HID) AS Hubs,
       SUM(p.Cost)  AS MonthlyCost
FROM CUSTOMER c
JOIN HUB  h ON h.CID = c.CID
JOIN PLAN p ON p.PID = h.PID
GROUP BY c.CID, c.Name
ORDER BY MonthlyCost DESC, c.CID
LIMIT 5;

-- R5. Number of automation rules per customer (customers with 0 rules included)
SELECT c.CID, c.Name, COUNT(r.RID) AS NumRules
FROM CUSTOMER c
LEFT JOIN HUB  h ON h.CID = c.CID
LEFT JOIN RULE r ON r.HID = h.HID
GROUP BY c.CID, c.Name
ORDER BY NumRules DESC, c.CID;
