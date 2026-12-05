# Bundled Navit map drawing style

`overlay/usr/share/apocalypi/navit-layout.xml` is the unmodified `navit/navit_layout_car_shipped.xml` from [Navit v0.5.5](https://github.com/navit-gps/navit/blob/v0.5.5/navit/navit_layout_car_shipped.xml), matching the installed Bullseye Navit 0.5.5 package. Git blob SHA: `3c25259c103d9b926b699ce2698696f878635d5f`.

The upstream COPYING notice and GPL-2 text from the same tag are retained alongside it. Source XML is included directly in the overlay; no network download or style generation is needed on the finished device. The launcher embeds the style in its per-opening map configuration, because the installed Debian/Raspberry Pi packages omit the wildcard layout files their default XML references.
