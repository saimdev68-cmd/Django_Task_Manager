class FilterMixin:
    def filter(self, queryset):
        filter = self.request.GET.get("filter")
        sort = self.request.GET.get("sort")

        if filter in ["pending", "completed", "failed"]:
            queryset = queryset.filter(status=filter)

        if sort == "oldest":
            queryset = queryset.order_by("created_at")
        elif sort == "newest":
            queryset = queryset.order_by("-created_at")
        else:
            queryset = queryset.order_by("-created_at")  

        return queryset