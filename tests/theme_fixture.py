"""Shared fixture token block for the offline theme tests.

The fixture mimics the shape of the verified package block (the light
``:root`` block plus the re-expressed dark selectors) with fabricated
values, so every theme test stays network-free; the real payload is
verified by the CI drift check and the resolver's own tests.
"""

FIXTURE_TOKEN_BLOCK = """\
/*arbora-design-tokens:begin*/
/* @knuckles-team/arbora-design-tokens 0.1.0: fixture block for offline tests. */
:root{--background:#eeeeee;--foreground:#111111;--card:#ffffff;--card-foreground:#111111;--border:#cccccc;--input:#999999;--ring:#245f70;--primary:#04bd88;--primary-foreground:#16251a;--muted:#dddddd;--muted-foreground:#555555;--accent:#dde9d8;--destructive:#963f37;--destructive-foreground:#ffffff;--chart-1:#3e634f;--chart-2:#2a5c75;--chart-3:#78520a;--chart-4:#963f37;--chart-5:#655946;--status-info:#2a5c75;--status-info-surface:#e0edf2;--status-warning:#78520a;--status-warning-surface:#f5eac8;--status-success:#346447;--status-success-surface:#e0ecdd;--status-danger-surface:#f6e2dd;--glass-chrome:rgb(247 248 242 / 82%);--glass-control:rgb(255 255 252 / 92%);--glass-reading:#ffffff;--glass-blur:16px;--text-meta:0.75rem;--text-meta-leading:1rem;--text-ui:0.875rem;--text-ui-leading:1.25rem;--text-body:1rem;--text-body-leading:1.5rem;--text-title:1.125rem;--text-title-leading:1.5rem;--text-heading:1.375rem;--text-heading-leading:1.75rem;--text-display:1.75rem;--text-display-leading:2.25rem;--measure-reading:72ch;--space-1:0.25rem;--space-2:0.5rem;--space-3:0.75rem;--space-4:1rem;--space-6:1.5rem;--space-8:2rem;--target-min:1.5rem;--target-comfortable:2.75rem;--control-height:2.25rem;--radius:0.75rem;--radius-control:0.5rem;--radius-surface:0.75rem;--radius-chrome:1rem;--motion-fast:150ms;--motion-context:180ms;--motion-panel:220ms;--motion-exit:160ms;--motion-ease:cubic-bezier(0.2, 0, 0, 1);--motion-ease-enter:cubic-bezier(0, 0, 0, 1);--motion-ease-exit:cubic-bezier(0.3, 0, 1, 1);--elevation-0:none;--elevation-1:0 1px 2px rgb(20 32 26 / 8%);--elevation-2:0 4px 12px rgb(20 32 26 / 10%), 0 1px 2px rgb(20 32 26 / 6%);--elevation-3:0 16px 40px rgb(20 32 26 / 16%), 0 2px 6px rgb(20 32 26 / 8%)}
:root[data-theme="dark"]{--background:#121c17;--foreground:#f1f5eb;--card:#1c2a22;--border:#405344;--muted:#16231c;--muted-foreground:#aabaa5;--ring:#9acfe1;--status-info:#a8d3e8;--status-success:#b5d6a8;--status-warning:#edd08a;--destructive:#f0b0a6}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--background:#121c17;--foreground:#f1f5eb;--card:#1c2a22;--border:#405344;--muted:#16231c;--muted-foreground:#aabaa5;--ring:#9acfe1;--status-info:#a8d3e8;--status-success:#b5d6a8;--status-warning:#edd08a;--destructive:#f0b0a6}}
/*arbora-design-tokens:end*/"""

# The variables every themed page must define or resolve through the block.
CORE_TOKENS = (
    "--background",
    "--foreground",
    "--card",
    "--border",
    "--muted-foreground",
    "--ring",
    "--status-info",
    "--status-success",
    "--destructive",
    "--text-body",
    "--text-meta",
    "--space-4",
    "--radius-control",
    "--target-comfortable",
)
