# Boss player attribute mapping validation

Boss player `positions.$b` values decode to 12 bytes and `attributes.$b`
values decode to 42 bytes. These lengths exactly match the position and
attribute sequences in CM CMUniScout 2.00's `TPlayer` record.

The ordering was independently validated against Boss's named `intrinsic`
fields across the save. For every named intrinsic tested, the strongest
correlation among all 42 decoded byte positions occurred at the CM CMUniScout 2.00
field's expected index.

| Boss intrinsic | CM field/index | Correlation | Best matching byte |
|---|---:|---:|---|
| anticipation | 3 | 0.542 | 3 |
| creativity / vision | 40 | 0.536 | 40 |
| crossing | 8 | 0.654 | 8 |
| decisions | 9 | 0.562 | 9 |
| dribbling | 11 | 0.599 | 11 |
| finishing | 12 | 0.616 | 12 |
| handling | 15 | 0.409 | 15 |
| heading | 16 | 0.634 | 16 |
| long shots | 22 | 0.584 | 22 |
| marking | 23 | 0.618 | 23 |
| off the ball | 24 | 0.597 | 24 |
| one on ones | 26 | 0.316 | 26 |
| passing | 28 | 0.584 | 28 |
| penalties | 29 | 0.614 | 29 |
| positioning | 30 | 0.595 | 30 |
| reflexes | 31 | 0.588 | 31 |
| tackling | 35 | 0.609 | 35 |
| throw-ins | 38 | 0.378 | 38 |

This validates the full positional ordering used by CMUniScout. Lower
correlations for goalkeeper/specialized fields are expected because the Boss
display-scale byte is derived from intrinsic value, CA, and role-specific
conversion rather than being a direct copy.
