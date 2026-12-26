include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-timereboot
PKG_VERSION:=1.0
PKG_RELEASE:=1

include $(INCLUDE_DIR)/package.mk

define Package/luci-app-timereboot
  SECTION:=luci
  CATEGORY:=LuCI
  TITLE:=Daily scheduled reboot for xiaohei
  DEPENDS:=+luci-base
  PKGARCH:=all
endef

define Build/Compile
endef

define Package/luci-app-timereboot/conffiles
/etc/config/timereboot
endef

define Package/luci-app-timereboot/install
	$(CP) ./root/* $(1)/
	chmod 755 $(1)/etc/uci-defaults/98-timereboot $(1)/usr/libexec/timereboot
endef

$(eval $(call BuildPackage,luci-app-timereboot))
