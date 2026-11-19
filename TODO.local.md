# TODO

## Admin

## Open

### FEAT-28 — Generate names: Manufacturer and Site pickers that narrow Device type and Location
- **What:** On the Generate names page (`GenerateForm` in `netbox_naming/forms.py`, rendered by `GenerateNamesView` in `netbox_naming/views.py`), add two optional pickers:
  1. `manufacturer` — `DynamicModelChoiceField(queryset=Manufacturer.objects.all(), required=False)`, placed before `device_type`; give `device_type` `query_params={"manufacturer_id": "$manufacturer"}` so its dropdown lists only that manufacturer's types.
  2. `site` — `DynamicModelChoiceField(queryset=Site.objects.all(), required=False)`, placed before `location`; give `location` `query_params={"site_id": "$site"}` so its dropdown lists only that site's locations (rooms).
  Update the `FieldSet("role", "device_type", "location", ...)` order to `role, manufacturer, device_type, site, location`.
- **Decided (user):** a Site picked with no Location still fills the `{site}` / `{site_slug}` tokens. Change `generate()` in `netbox_naming/generator.py` to take `site=None` and build `NamingContext(site=location.site if location is not None else site, ...)`. Manufacturer is filter-only: it does not reach `generate()`.
- **Why:** the Device type and Location dropdowns list every type and every location in NetBox. Picking a manufacturer or building first narrows them to a usable list.
- **Request:** "when generating a name, can you please add manufactuerer, and site fields. So, a user would first enter the manufactuerer of the device, then have the device type be sorted, and as well first enter the site (building), and have the location be sorted by the room".
- **Files:** `netbox_naming/forms.py`, `netbox_naming/views.py`, `netbox_naming/generator.py`, `netbox_naming/tests/test_generator_views.py`, `netbox_naming/tests/test_generator.py`.
- **Docs:** `CHANGELOG.md` entry.
- **Gotchas:**
  - `GenerateNamesView.get()` calls `generator.generate(**form.cleaned_data)`. Adding a `manufacturer` field breaks that call with an unexpected-kwarg error unless the view drops it (or passes the fields by name). `site` must be accepted by `generate()`.
  - The same view restricts each picker's queryset to what the user can view (`model.objects.restrict(request.user, "view")` loop over `role`/`device_type`/`location`). Add `("manufacturer", Manufacturer)` and `("site", Site)` to that loop, so a hidden id fails validation like the others do.
  - If both Site and Location are given and `location.site != site`, raise a `ValidationError` in `GenerateForm.clean()` on `location`. Don't silently pick one of them.
  - `test_generator_views.py` has a `PICKERS` tuple of permissions the test user needs (`dcim.view_devicerole`, `dcim.view_devicetype`, `dcim.view_location`). Add `dcim.view_manufacturer` and `dcim.view_site`.
  - A Site-only context now also affects counters scoped "per site/location" (via `NamingContext.site`). That's intended, but cover it in a test.
- **Acceptance:** run the plugin test suite (`netbox_naming/tests`, the same command this repo already uses) and it passes, with new cases showing: (a) a role plus a Site with no Location renders names whose `{site}` token comes from that site; (b) a Location whose site differs from the chosen Site gives a form error on `location`; (c) a hidden Manufacturer or Site id gives a form error on that field; (d) `GenerateForm().fields["device_type"].query_params == {"manufacturer_id": "$manufacturer"}` and `fields["location"].query_params == {"site_id": "$site"}`.
- **Out of scope:** `NamingConventionForm`'s Preview section (`preview_location`) and its `role`/`device_type` pickers. Per the user, this item covers the Generate page only. No model or migration changes.
- **Open questions:** none.
- **Plan:** full.
- **Source:** user request, 2026-11-19.
- **Route:** standard
