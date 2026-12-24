# Examples — SYNTHETIC SAMPLE DATA

Every file here is generated sample data with deliberately planted issues
(any-any firewall rule, shadowed rule, `p=none` DMARC, exposed database
port, unsegmented printer). It is **not** Erik's network or any real
network's records, and the DKIM key material is fake bytes, not a real
key. IPs are RFC1918 / documentation ranges. Used by
`python3 -m netdefense demo` and the tests; quote its numbers only as
synthetic.
